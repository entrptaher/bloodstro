// usage: node lh-all.mjs <baseUrl> <path,path,...>   -> one JSON line: Lighthouse scores of every page, mobile and desktop.
// All four categories (performance, accessibility, best-practices, seo); one headless Chrome for the whole run.
// Visual phase only (BS_VISUAL=1). Modules come from /home/ubuntu/dev/bench/node_modules (lighthouse, chrome-launcher, playwright).
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const req = createRequire('/home/ubuntu/dev/bench/package.json');
const load = async (name) => import(pathToFileURL(req.resolve(name)).href);
const lighthouse = (await load('lighthouse')).default;
const chromeLauncher = await load('chrome-launcher');
const { chromium } = await load('playwright');
const desktop = (await import(pathToFileURL(req.resolve('lighthouse')).href.replace(/core\/index\.js$/, 'core/config/desktop-config.js'))).default;

const [base, pagesArg] = process.argv.slice(2);
if (process.env.BS_VISUAL !== '1') { console.log(JSON.stringify({ skipped: 'browser phase; set BS_VISUAL=1' })); process.exit(0); }
const chrome = await chromeLauncher.launch({ chromePath: chromium.executablePath(), chromeFlags: ['--headless=new', '--no-sandbox', '--disable-gpu'] });
const cats = ['performance', 'accessibility', 'best-practices', 'seo'];
const out = {};
try {
  for (const path of pagesArg.split(',')) {
    out[path] = {};
    for (const [mode, config] of [['mobile', undefined], ['desktop', desktop]]) {
      const r = await lighthouse(base + path, { port: chrome.port, output: 'json', logLevel: 'error', onlyCategories: cats }, config);
      const s = {};
      for (const c of cats) s[c] = Math.round((r.lhr.categories[c].score ?? 0) * 100);
      s.failing = Object.values(r.lhr.audits).filter((a) => a.score !== null && a.score < 1 && a.scoreDisplayMode === 'binary').map((a) => a.id).slice(0, 12);
      out[path][mode] = s;
    }
  }
} finally {
  await chrome.kill();
}
console.log(JSON.stringify({ lighthouse: req('lighthouse/package.json').version, pages: out }));
