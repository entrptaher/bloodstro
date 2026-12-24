# design-site progress
- [x] restyle both twins, one global.css (identical bytes): `cmp bloodstro-demo/src/styles/global.css astro-compare/src/styles/global.css`
- [x] fonts self-hosted (public/fonts, 3 woff2 = 58 KB, 2 preloaded), no raster images
- [x] checks: `scripts/compare.py` 0 differ, `test/routes.sh` 0 failed, `test/islands.py` (now incl. BenchCard) passes on 4481; `design/site/islands-astro.py` (same checks) passes on 4482
- [x] bloody: header drip on load, drip dividers on h2, ink-bleed stamps (SVG filter), 404 crime scene, red search caret, scroll-driven reading bar (CSS only), hatched bars
- [x] BenchCard island (Blood wasm / custom element), data from src/data/bench.json made by design/site/gen-bench.py from bench/results
- [x] shots: `python design/site/shoot.py` + `python3 design/site/compare.py` -> design/site/shots/compare.html
- [ ] not done: copy buttons, "/" shortcut (island API has no clipboard/focus op, see REQUESTS.md), dripping caret (caret is red only), Lighthouse before/after (lead: bench runs it)
Weights: weight-before-*.txt, weight-after-*.txt
