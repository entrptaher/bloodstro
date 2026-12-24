# design-brand progress
- [x] 1 fonts: design/fonts (Anton + IBM Plex Mono as "Bloodstro Mono", both OFL). Open Mono NOT vendored: no license found. `ls design/fonts`
- [x] 2 brand: design/brand/{logo,mark,favicon}.svg, bloodstro/editor/icon.{svg,png}. `python3 design/gen_brand.py`
- [x] 3 graphics: design/img/*.svg incl. animated drips/bars/cursor, bench from json. `python3 design/gen_graphics.py && python3 design/gen_bench_svg.py`
- [x] 4 README rewrite, checked with cmark-gfm + headless Chromium (GitHub markdown API call was blocked by the sandbox policy). screenshots in ~/rc/readme-*.png
- [x] 5 design/README.md, components.css, demo.html
- [x] new reqs: shots/*.webp (6 side-by-side), islands.webp, dev-loop.webp; drip divider; nav buttons
- note: re-run gen_shots.py after design-site finishes restyling; bench cards regenerate from bench/results when bench finishes.
