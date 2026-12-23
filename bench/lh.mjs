// Usage: node lh.mjs <baseUrl> <path,path,...> [runs]   -> JSON of median Lighthouse metrics per page
import lighthouse from 'lighthouse';
import * as chromeLauncher from 'chrome-launcher';
import { chromium } from 'playwright';

const [base, pagesArg, runsArg] = process.argv.slice(2);
const runs = Number(runsArg || 3);
const chrome = await chromeLauncher.launch({
  chromePath: chromium.executablePath(),
  chromeFlags: ['--headless=new', '--no-sandbox', '--disable-gpu'],
});
const med = (a) => a.slice().sort((x, y) => x - y)[Math.floor(a.length / 2)];
const out = {};
for (const path of pagesArg.split(',')) {
  const samples = [];
  for (let i = 0; i < runs; i++) {
    const r = await lighthouse(base + path, { port: chrome.port, output: 'json', logLevel: 'error', onlyCategories: ['performance'] });
    const a = r.lhr.audits;
    samples.push({
      score: r.lhr.categories.performance.score * 100,
      fcp: a['first-contentful-paint'].numericValue, lcp: a['largest-contentful-paint'].numericValue,
      tbt: a['total-blocking-time'].numericValue, cls: a['cumulative-layout-shift'].numericValue,
      si: a['speed-index'].numericValue, tti: a['interactive'].numericValue,
      bytes: a['total-byte-weight'].numericValue, requests: a['network-requests'].details.items.length,
    });
  }
  const o = { runs };
  for (const k of Object.keys(samples[0])) o[k] = med(samples.map((s) => s[k]));
  out[path] = o;
}
await chrome.kill();
console.log(JSON.stringify({ lighthouse_version: (await import('lighthouse/package.json', { with: { type: 'json' } })).default.version, preset: 'mobile (default, simulated throttling)', pages: out }));
