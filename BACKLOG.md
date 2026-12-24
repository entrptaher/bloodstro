# Unfinished work (from conformance/FAILURES.md, REQUESTS.md, STATUS.md, GAPS.md)

Each item: fix + a test that fails before and passes after (unit test, cli/fixtures/e2e.sh, or conformance check).
Mark `[x]` with the commit hash when done. Owners per RESUME.md table (updated below).

## compiler (owner: core-compiler; files: bloodstro/cli/src/{parse,codegen,gen,css,front,ast}.blood)
- [ ] spread props `{...p}` on components and elements
- [ ] dynamic tags (`let Tag = "h2"` then `<Tag>`)
- [ ] attribute shorthand `{id}`
- [ ] `style={{ color: c }}` object form
- [ ] `is:raw`
- [ ] nested arrays in `class:list`
- [ ] untyped literals `{1 + 1}` and `define:vars={{n: 5}}` type-check
- [ ] `data-a={false}` -> `data-a="false"`, `data-t={true}` -> `data-t="true"`; boolean HTML attrs follow Astro
- [ ] MDX `{/* comment */}` renders nothing
- [ ] MDX heading with expression `# {fm_title}` gets the slug of the rendered value
- [ ] `[lang]-[version]` multiple params in one segment
- [ ] getStaticPaths `props` reach the page
- [ ] `inline_limit` on one line with closing brace parsed

## runtime + build (owner: core-runtime; files: bloodstro/rt/src/*, bloodstro/cli/src/{main,build,project,scaffold,islands,util}.blood)
- [ ] redirects: 308 answers 308 (not shadowed by redirect html); `/old/` trailing slash redirects; POST to redirected path -> 308 like Astro
- [ ] `ctx.rewrite(path)` (middleware and pages), URL unchanged, re-runs route
- [ ] `build.format` file | directory | preserve
- [ ] static param values with spaces / non-ASCII (`hello world`, `café`) prerender and serve, params decoded
- [ ] 500 error page (`src/pages/500.bstro`) for failed renders; trap in primary shard must not end the server (supervisor process that never runs user code)
- [ ] OPTIONS on static pages -> 204 with Allow; Accept-Encoding q-values honoured
- [ ] dev: compile error shown in the browser as an overlay (Blood look) with file:line, server stays up; dev does not refuse connections during rebuild (keep old server until new is ready, then swap)
- [ ] HTML minify also for SSR responses (config `compress_html`)
- [ ] `bloodstro preview` after rebuild: no stale worker processes
- [ ] `bloodstro new` starter template and dev error overlay styled with design/tokens.css + design/components.css + design/fonts

## content + islands (owner: content-islands; files: bloodstro/content/*, bloodstro/islands/*, bloodstro-demo/src/islands/*)
- [x] markdown raw `<script>`/HTML passthrough matches Astro (respecting `allow_html`; demo/Astro parity) (f7840eb, 54f5be2)
- [x] two-space hard break `a  \nb` -> `<br>`; backslash break without extra space (already correct in content; conformance hr_break passes, 54f5be2)
- [ ] `<!-- c -->` in markdown matches Astro (NOT done: minifier drops comments, request posted in REQUESTS.md)
- [x] smartypants closing apostrophe at end of text -> ’ (f7840eb)
- [x] `{x}` in a plain `.md` page is literal text (only MDX evaluates expressions) (f7840eb)
- [x] island API: `focus`, clipboard write, global keydown listener, window scroll; then in the demo AND the Astro twin (identical UI text): copy buttons on code blocks and install command, `/` focuses search (f7f092d ops, e834736 demo+twin)
- [x] ThemeToggle starts from the current theme (first click visibly toggles); update test/islands.py and design/site/islands-astro.py (e834736)
- [x] dripping caret in the search panel (both twins, identical CSS) (e834736)

## after all of the above (owner: lead)
- [ ] conformance re-run, docs/check.sh re-run
- [ ] bench/final.sh on an idle machine (nothing else running)
- [ ] regenerate design/gen_bench_svg.py, design/site/gen-bench.py, screenshots, README table
- [ ] push
