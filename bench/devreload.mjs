// Usage: node devreload.mjs <baseUrl> <path> <fileToEdit> <runs>
// Opens the page in headless Chromium against a running dev server, appends a unique token to the markdown file,
// and records (a) when the browser fires a new `load` event (a reload), (b) when the token is visible in the DOM,
// (c) whether the document survived (window.__bench marker kept => in-place HMR, lost => full reload),
// (d) the dev-client transport seen (EventSource /_bs/dev = SSE, WebSocket = Vite HMR).
// The file is restored in `finally`. Prints one JSON object.
import { chromium } from 'playwright';
import fs from 'node:fs';

const [base, urlPath, file, runsArg] = process.argv.slice(2);
const runs = Number(runsArg || 5);
const orig = fs.readFileSync(file);
const browser = await chromium.launch();
const out = { runs: [], transports: {} };
try {
  const page = await browser.newPage();
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Network.enable');
  cdp.on('Network.webSocketCreated', (e) => { out.transports.websocket = (out.transports.websocket || []).concat(e.url); });
  page.on('request', (r) => { if (/_bs\/dev/.test(r.url())) out.transports.sse = (out.transports.sse || []).concat(r.url()); });
  let loads = 0;
  let lastLoadAt = 0;
  page.on('load', () => { loads++; lastLoadAt = performance.now(); });
  await page.goto(base + urlPath, { waitUntil: 'load' });
  await page.waitForTimeout(1500);
  for (let i = 0; i < runs; i++) {
    const token = `DEVTOKEN${process.hrtime.bigint()}`;
    await page.evaluate(() => { window.__bench = 1; });
    const loadsBefore = loads;
    const t0 = performance.now();
    fs.appendFileSync(file, `\n\n${token}\n`);
    let reloadAt = null, tokenAt = null;
    const deadline = t0 + 60000;
    while (performance.now() < deadline) {
      if (reloadAt === null && loads > loadsBefore) reloadAt = lastLoadAt - t0;
      try {
        const st = await page.evaluate((t) => ({ has: document.body && document.body.innerText.includes(t), kept: window.__bench === 1 }), token);
        if (st.has && tokenAt === null) {
          tokenAt = performance.now() - t0;
          if (!st.kept) { for (let k = 0; k < 500 && loads === loadsBefore; k++) await new Promise((r) => setTimeout(r, 10)); }
          if (reloadAt === null && loads > loadsBefore) reloadAt = lastLoadAt - t0;
          out.runs.push({ token_in_dom_ms: tokenAt, load_event_ms: reloadAt, full_reload: !st.kept });
          break;
        }
      } catch { /* navigation in flight */ }
      await new Promise((r) => setTimeout(r, 5));
    }
    if (tokenAt === null) out.runs.push({ token_in_dom_ms: null, load_event_ms: reloadAt, full_reload: null, timeout: true });
    await page.waitForTimeout(1500);
  }
} finally {
  fs.writeFileSync(file, orig);
  await browser.close();
}
console.log(JSON.stringify(out));
