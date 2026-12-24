# Unfinished work (from conformance/FAILURES.md, REQUESTS.md, STATUS.md, GAPS.md)

Each item: fix + a test that fails before and passes after (unit test, cli/fixtures/e2e.sh, or conformance check).
Mark `[x]` with the commit hash when done. Owners per RESUME.md table (updated below).

## compiler (owner: core-compiler; files: bloodstro/cli/src/{parse,codegen,gen,css,front,ast}.blood)
- [x] spread props `{...p}` on components and elements (fa69507; elements take `(name, value)` pairs, components take a `Props` value, later attrs override; proof: unit tests in cli/src/{parse,codegen_tests}.blood + `ONLY=render,styles,markdown bash bloodstro/conformance/run.sh`: render spread_props)
- [x] dynamic tags (`let Tag = "h2"` then `<Tag>`) (fa69507; render dynamic_tag)
- [x] attribute shorthand `{id}` (fa69507; render attr_shorthand)
- [x] `style={{ color: c }}` object form (fa69507; camelCase -> kebab-case; render style_object)
- [x] `is:raw` (fa69507; render is_raw)
- [x] nested arrays in `class:list` (fa69507; render class_list_nested)
- [x] untyped literals `{1 + 1}` and `define:vars={{n: 5}}` type-check (fa69507; styles lit_expr, lit_vars)
- [x] `data-a={false}` -> `data-a="false"`, `data-t={true}` -> `data-t="true"`; boolean HTML attrs follow Astro (fa69507; Astro's htmlBooleanAttributes/htmlEnumAttributes lists; render attr_false_omitted, attr_data_true, attr_true)
- [x] MDX `{/* comment */}` renders nothing (fa69507; mdx mdx_comment)
- [x] MDX heading with expression `# {fm_title}` gets the slug of the rendered value (edebec8; unit test codegen_tests "heading id with an expression"; `# {fm_title}` with title "T & U" builds `<h1 id="t--u">T &amp; U</h1>`)
- [x] `[lang]-[version]` multiple params in one segment (03aa969; mixed segments route as one param and are split in r_<n>; unit test gen.blood "segments with text"; preview: /v/en-1.0 -> `L:en V:1.0`, /v/de-2-beta -> `L:de V:2-beta`, /v/x -> 404; no conformance check exists)
- [x] getStaticPaths `props` reach the page (0ad648d compiler side: r_<n> copies the matching path's `__prop:*` params into ctx. Blocked on rt: Blood refuses methods on `bloodstro.rt.StaticPath`/`Ctx` declared outside the rt package, so `StaticPath.with_prop` + `Ctx.prop` must go in rt/src/ctx.blood: requested [to:core-runtime] in REQUESTS.md with the code. Verified with those two fns patched into a generated _fw/rt: /pr/a -> `T:Alpha`, /pr/b -> `T:Beta`. Conformance static-paths props still fails until rt lands) (rt side 501ce0e: StaticPath.with_prop, Ctx.prop, unit-tested; conformance not re-run)
- [x] `inline_limit` on one line with closing brace parsed (bug is in cli/src/project.blood `field_value`, owned by core-runtime; fix + unit test posted [to:core-runtime] in REQUESTS.md) (501ce0e, unit test)

## runtime + build (owner: core-runtime; files: bloodstro/rt/src/*, bloodstro/cli/src/{main,build,project,scaffold,islands,util}.blood)
- [x] redirects: 308 answers 308 (not shadowed by redirect html); `/old/` trailing slash redirects; POST to redirected path -> 308 like Astro (501ce0e)
- [x] `ctx.rewrite(path)` (middleware and pages), URL unchanged, re-runs route (501ce0e)
- [x] `build.format` file | directory | preserve (501ce0e)
- [x] static param values with spaces / non-ASCII (`hello world`, `café`) prerender and serve, params decoded (501ce0e)
- [x] 500 error page (`src/pages/500.bstro`) for failed renders; trap in primary shard must not end the server (supervisor process that never runs user code) (501ce0e) (limit: the request that traps gets a reset connection, not a 500; Blood cannot catch traps)
- [x] OPTIONS on static pages -> 204 with Allow; Accept-Encoding q-values honoured (501ce0e)
- [x] dev: compile error shown in the browser as an overlay (Blood look) with file:line, server stays up; dev does not refuse connections during rebuild (keep old server until new is ready, then swap) (6c3da81)
- [x] HTML minify also for SSR responses (config `compress_html`) (6c3da81)
- [x] `bloodstro preview` after rebuild: no stale worker processes (6c3da81)
- [x] `bloodstro new` starter template and dev error overlay styled with design/tokens.css + design/components.css + design/fonts (6c3da81)

## content + islands (owner: content-islands; files: bloodstro/content/*, bloodstro/islands/*, bloodstro-demo/src/islands/*)
- [x] markdown raw `<script>`/HTML passthrough matches Astro (respecting `allow_html`; demo/Astro parity) (f7840eb, 54f5be2)
- [x] two-space hard break `a  \nb` -> `<br>`; backslash break without extra space (already correct in content; conformance hr_break passes, 54f5be2)
- [x] `<!-- c -->` in markdown matches Astro (NOT done: minifier drops comments, request posted in REQUESTS.md) (501ce0e: post.blood keeps comments; e2e "minify: comment kept")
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
