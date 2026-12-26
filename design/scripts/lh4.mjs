// usage: node design/scripts/lh4.mjs <base> <path,...>  -> per page: 4 category scores + failing audits (score < 1), one run, mobile default
if (process.env.BS_VISUAL !== '1') { console.error("browser check: runs only with BS_VISUAL=1 (browser check)"); process.exit(1); }
import { createRequire } from 'module';
const require = createRequire(new URL('../../bench/package.json', import.meta.url));
const lighthouse = (await import(require.resolve('lighthouse'))).default;
const chromeLauncher = await import(require.resolve('chrome-launcher'));
const pw = await import(require.resolve('playwright')); const chromium = pw.chromium || pw.default.chromium;
const [base, pagesArg] = process.argv.slice(2);
const chrome = await chromeLauncher.launch({ chromePath: chromium.executablePath(), chromeFlags: ['--headless=new', '--no-sandbox', '--disable-gpu'] });
const out = {};
for (const path of pagesArg.split(',')) {
  const r = await lighthouse(base + path, { port: chrome.port, output: 'json', logLevel: 'error', onlyCategories: ['performance', 'accessibility', 'best-practices', 'seo'] });
  const L = r.lhr, c = L.categories;
  const fails = [];
  for (const cat of Object.values(c)) for (const ref of cat.auditRefs) {
    const a = L.audits[ref.id];
    if (ref.weight > 0 && a.score !== null && a.score < 1) { fails.push(`${cat.id}:${a.id}=${a.score}${a.displayValue ? ' (' + a.displayValue + ')' : ''}`); if (process.env.LH_DETAIL && cat.id == 'accessibility') for (const it of (a.details && a.details.items || []).slice(0, 6)) fails.push('   ' + (it.node ? it.node.selector + ' | ' + (it.node.explanation || '').split('\n').slice(0,2).join(' ') + ' | ' + (it.node.snippet || '').slice(0, 120) : JSON.stringify(it).slice(0, 200))); }
  }
  out[path] = { perf: c.performance.score * 100, a11y: c.accessibility.score * 100, bp: c['best-practices'].score * 100, seo: c.seo.score * 100,
    cls: L.audits['cumulative-layout-shift'].numericValue, lcp: Math.round(L.audits['largest-contentful-paint'].numericValue), fails };
  console.log(path, JSON.stringify(out[path]));
}
await chrome.kill();
