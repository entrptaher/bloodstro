# design-site progress
- [x] 1 restyle both sites, one global.css (identical bytes), fonts in public/fonts, no scoped styles. proof: `cmp bloodstro-demo/src/styles/global.css astro-compare/src/styles/global.css`
- [x] 2 compare.py 0 differ, routes.sh 0 failed, islands.py passes (static, port 4481)
- [x] 3 shots: `bloodstro/islands/.venv/bin/python design/site/shoot.py` (needs previews on 4481/4482)
- [ ] 4 new requirements (drips, interactive islands, compare.html, weights, Lighthouse)
Weights before: design/site/weight-before-*.txt
