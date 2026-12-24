# Parity round 2: every `partial`/`missing` row in bloodstro/docs/guides/parity.md and bench/ASTRO_FEATURES.md

Rules: RESUME.md applies. Each item = implementation + test that fails before and passes after + a conformance check in
bloodstro/conformance (add it in your own area file under `bloodstro/conformance/areas/<owner>_*.py`; the runner picks up all area files)
+ tick here with the commit hash. If Blood cannot express it, mark `[~]` with the reason and add it to GAPS.md.
"Astro behavior" = docs.astro.build for v7.5.3 and the installed package at astro-compare/node_modules/astro; diff real Astro output where cheap.
First re-verify each row: some were fixed in round 1 (spread, dynamic tags, rewrite, build.format, 500, getStaticPaths props); tick those with the proof.

## runtime (owner: rt-agent; files: bloodstro/rt/**, bloodstro/extras/** (wiring into rt), conformance/areas/rt_*.py)
- [ ] streaming SSR: flush head before slow work; chunked responses; streaming endpoint responses
- [ ] middleware `next()`, `sequence()`, response body replacement, typed `locals`
- [ ] sessions (`ctx.session` get/set/delete/regenerate/destroy; memory + file driver; signed cookie id)
- [ ] actions (`/_actions/*`, typed input via @derive(std.Json), form + JSON, errors, `ctx.call_action`) incl. progressive-enhancement form posts
- [ ] security: `checkOrigin` for cross-origin form POSTs (default on, like Astro), max body size option, CSP wiring from extras
- [ ] i18n routing wired (config locales/defaultLocale/prefixDefaultLocale/fallback, `ctx.current_locale`, `ctx.preferred_locale(s)`, locale URL helpers, fallback rewrite)
- [ ] typed env wired (`env` schema in config, server/client/public/secret, validation at build and start, `ctx.env`)
- [ ] logger (levels, `--verbose`/`--silent`, request log line in dev)
- [ ] route caching (Astro 7 `cache` / response cache headers helper, in-memory cache for on-demand routes with TTL + revalidate)
- [ ] `HOST`/`PORT` env vars for the server binary; `Astro.clientAddress` equivalent; `ctx.cookies` set/delete with options
- [x] (6f45fdc) paginate shape: `data`, `start`, `end`, `total`, `current_page`, `size`, `last_page`, `url.{current,prev,next,first,last}`; Astro-like URL pattern option
- [ ] server islands runtime (`/_server-islands/*` endpoint rendering a component with encrypted props)

## compiler (owner: compiler-agent; files: bloodstro/cli/src/{parse,codegen,gen,css,front,ast}.blood + unit tests, conformance/areas/compiler_*.py)
- [ ] ternary `?:` and other expression forms Astro templates allow (Blood `if` expression already works; add `a ? b : c` sugar)
- [ ] `slots.render(name, args)` and slots with function children
- [ ] `transition:name`, `transition:animate`, `transition:persist` directives wired to extras router
- [ ] client directive options: `client:visible={{rootMargin}}`, `client:idle={{timeout}}`, `client:only` fallback slot, custom client directives via config
- [ ] `server:defer` server islands codegen (fallback slot, props encryption) with rt-agent's endpoint
- [ ] script bundling: resolve relative `import` in hoisted scripts, bundle + minify per page, code-split shared chunks (shell out to esbuild only if a pure-Blood path is impractical; record the decision), TypeScript in `<script lang="ts">` via the same path
- [ ] full route priority rules (segment count, prerendered before on-demand, endpoints before pages) with tests
- [ ] `import.meta.glob`-style helper and `?raw`/`?url` asset imports equivalents in frontmatter

## content (owner: content-agent; files: bloodstro/content/**, bloodstro/extras/src/{img,code}*.blood, conformance/areas/content_*.py)
- [ ] data collections: JSON, YAML, TOML loaders, `file()` loader (one file, many entries), custom loader functions, `reference()` between collections, `image()` schema helper
- [ ] images in Markdown `![](./x.png)` optimized through extras img (width/height, srcset, lazy)
- [ ] markdown plugin hooks (remark/rehype equivalent: Blood functions over the md AST/HTML, configured in config), heading ids customizable
- [ ] syntax highlighting: more languages (at least js, ts, jsx, tsx, json, bash, sh, rust, go, python, css, html, yaml, toml, md, diff, sql, blood) and Shiki-compatible theme names/css-variables output
- [ ] live collections (on-demand loaders at request time)
- [ ] image service: `/_bs/image` on-demand endpoint (server output), remote images with allowlist, lossy WebP if feasible, `layout` option + generated CSS, SVG components
- [ ] fonts API (local + downloaded providers at build time, preload, fallback metrics)

## build + CLI (owner: build-agent; files: bloodstro/cli/src/{main,build,project,scaffold,islands,util,post}.blood, cli/scripts/**, cli/fixtures/**, workspace.blood, package.lock, STATUS.md, conformance/areas/build_*.py)
- [ ] COLD BUILD TIME and BUILD MEMORY: demo cold 13 s / ~940 MB peak RSS vs Astro 2.9 s / 450 MB. Profile (`/usr/bin/time -v`, `blood --self-profile`, per-phase timers), measure CPU time (user+sys) and peak RSS, which are robust to load, plus wall time with `nice` noted. Targets: cold < 5 s, peak RSS < 450 MB, warm one-page rebuild < 0.5 s. Ideas: precompile rt/content/islands once per toolchain into a shared read-only store, generate fewer/smaller units, `--dev` codegen for dev, cap blood parallelism to bound memory, build island wasm with one shared runtime object, avoid re-checking unchanged generated code.
- [ ] CLI parity: `--host`, `--open`, `--config`, `--root`, `info`, `sync` (if a generated-types step exists), `add <integration>`
- [ ] integration API: hooks (config:setup, build:start, build:done, server:setup, route injection, middleware injection) as Blood modules in config; `bloodstro add` installs one
- [ ] `bloodstro dev` HMR for CSS (swap stylesheet without reload) and island re-mount without full reload
- [ ] adapters: static, standalone server, plus a Docker image recipe and a systemd unit generator (deploy parity with @astrojs/node docs)

## after all (owner: lead)
- [ ] refresh bloodstro/docs/guides/parity.md from the code (verified), docs/check.sh, conformance full run
- [ ] benchmark on an idle machine, regenerate charts/screenshots, push
