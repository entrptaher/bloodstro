// Usage: node weight.mjs <baseUrl> <path,path,...>
// Loads each page in headless Chromium (scrolls to bottom to trigger visible/idle islands), records every
// response: type, raw bytes, gzip(-9) bytes, brotli(q11) bytes, and the bytes actually transferred.
// Also runs generic island checks (see README section "Island selectors").
import { chromium } from 'playwright';
import zlib from 'node:zlib';

const [base, pagesArg] = process.argv.slice(2);
const pages = pagesArg.split(',');
const gz = (b) => zlib.gzipSync(b, { level: 9 }).length;
const br = (b) => zlib.brotliCompressSync(b, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 11 } }).length;
const type_is_html = (ct) => /html/.test(ct);
function classify(url, ct) {
  const p = new URL(url).pathname;
  if (/html/.test(ct)) return 'html';
  if (/css/.test(ct) || p.endsWith('.css')) return 'css';
  if (/javascript|ecmascript/.test(ct) || /\.m?js$/.test(p)) return 'js';
  if (/wasm/.test(ct) || p.endsWith('.wasm')) return 'wasm';
  if (/^image\//.test(ct)) return 'image';
  if (/font/.test(ct)) return 'font';
  return 'other';
}
const browser = await chromium.launch();
const out = {};
for (const path of pages) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  const seen = [];
  const pending = [];
  page.on('response', (r) => pending.push((async () => {
    try {
      const body = await r.body();
      const ct = r.headers()['content-type'] || '';
      const sizes = await r.request().sizes();
      const inl = type_is_html(ct) ? [...body.toString().matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map(m => Buffer.from(m[1])) : [];
      seen.push({ inlineJs: inl.reduce((a, b) => a + b.length, 0), inlineJsGzip: inl.length ? gz(Buffer.concat(inl)) : 0, inlineJsBrotli: inl.length ? br(Buffer.concat(inl)) : 0, url: r.url(), type: classify(r.url(), ct), status: r.status(), raw: body.length,
        gzip: gz(body), brotli: br(body), transfer: sizes.responseBodySize,
        encoding: r.headers()['content-encoding'] || 'identity' });
    } catch { /* redirects have no body */ }
  })()));
  const t0 = Date.now();
  const resp = await page.goto(base + path, { waitUntil: 'networkidle' });
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.waitForTimeout(800);
  await Promise.all(pending);
  const byType = {};
  const inlineJs = { raw: 0, gzip: 0, brotli: 0 };
  const tot = { raw: 0, gzip: 0, brotli: 0, transfer: 0, requests: 0 };
  for (const s of seen.filter((s) => s.url.startsWith(base))) {
    const t = (byType[s.type] ??= { raw: 0, gzip: 0, brotli: 0, transfer: 0, requests: 0 });
    for (const k of ['raw', 'gzip', 'brotli', 'transfer']) { t[k] += s[k]; tot[k] += s[k]; }
    t.requests++; tot.requests++;
    inlineJs.raw += s.inlineJs; inlineJs.gzip += s.inlineJsGzip; inlineJs.brotli += s.inlineJsBrotli;
  }
  out[path] = { status: resp.status(), load_ms: Date.now() - t0, total: tot, inline_js_in_html: inlineJs, byType };
  await ctx.close();
}
// Generic island checks
const checks = {};
async function check(name, fn) { try { checks[name] = await fn(); } catch (e) { checks[name] = false; } }
{
  const ctx = await browser.newContext(); const page = await ctx.newPage();
  await check('search', async () => {
    await page.goto(base + '/search', { waitUntil: 'networkidle' });
    await page.waitForTimeout(500);
    await page.fill('input[type=search]', 'css');
    await page.waitForSelector('a[href^="/blog/"]', { timeout: 3000 });
    return true;
  });
  await check('counter', async () => {
    await page.goto(base + '/about', { waitUntil: 'networkidle' });
    await page.locator('button[aria-label="Increment"]').scrollIntoViewIfNeeded();
    await page.waitForTimeout(500);
    await page.click('button[aria-label="Increment"]');
    await page.click('button[aria-label="Increment"]');
    return (await page.locator('output').first().textContent()).trim() === '2';
  });
  await check('theme', async () => {
    await page.goto(base + '/', { waitUntil: 'networkidle' });
    await page.click('button[aria-label="Toggle theme"]');
    return (await page.evaluate(() => document.documentElement.dataset.theme)) === 'dark';
  });
  await ctx.close();
}
await browser.close();
console.log(JSON.stringify({ pages: out, island_checks: checks }));
