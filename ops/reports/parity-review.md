# Parity review (parity-reviewer), 2026-12-24 07:2x-07:45 UTC

Method: Chromium (Playwright) at 1280x900 and 390x844 on the Bloodstro static dist (`~/.cache/bs-demo/demo/dist`, served on 4470), the Astro static dist (`astro/dist-static`, 4471), the Bloodstro server build (`demo-ssr/dist/server`, 4473) and the Astro server build (`astro-conf/dist-ssr`, node entry, 4472). Full-page screenshots in `_work/shots/review-<page>-{bs,astro}[-m].png`. Probe scripts: `_work/review-scripts/pr_*.mjs`. No source edited, no blood build run. Servers killed.

Caveats about the setup itself:
- Port 4321 does NOT serve `~/.cache/bs-demo/demo/dist`. Its cwd is `~/.cache/bs-lead/fieldnotes/site/dist`, an older build (home table 76/81, generated 07:11, no Docs row). I used my own server on the real demo dist.
- `astro/dist-ssr` (04:59) is stale: it has no /island /session /cache /live routes. The matching server build is `astro-conf/dist-ssr` (07:04), which is what the checks use. Both server builds ran; all five on-demand pages are runnable.
- dists were rebuilt at 07:35 while I reviewed; findings below were re-verified against the 07:35 files.

## Answers to the user's two claims
1. "Some showcase pages are missing": partly true.
   - Missing in Bloodstro: `/posts/callouts-in-mdx` and `/posts/mixing-components-and-data` (Astro has 14 `/posts/*` redirect pages, Bloodstro 12).
   - Present in Bloodstro only: `/docs/**` (6 pages, no twin).
   - Not in the demo or twin at all although the plan lists them: Actions page, middleware `sequence` page, Bench page (all `[ ]` in PARITY_PLAN, correctly unticked), plus no RSS/`/api/posts.json`/`/search` rows in the table.
   - No page in the nav (Home, Blog, Search, About) leads to any showcase page; all 20 are reachable only from the home table.
2. "Some rows wrongly marked right": true. No row is a clean "equal to Astro" on everything it claims; see the table. The worst is Client directives (the twin is not Astro's feature) and Sitemap (byte-equality does not hold on the 07:35 dists).

## Table
Verdicts: correct = the check tests what the row claims and I reproduced it; overstated = the pass is real but the check misses part of the claim; wrong = I can reproduce a difference the row says does not exist.

| page | claimed | verdict | evidence | owner |
|---|---|---|---|---|
| View transitions /transitions | 6/6, 0.0% | overstated | Text equal and persisted input survives list->detail->back on both (my probe: value `abc` kept, no reload). But `<main>` has 30 elements vs 22: 8 inline `<style>` tags inside main on Bloodstro that Astro hoists. The check compares transition facts and text only; the browser probe checks one click, not Back/Forward. | demo-agent |
| Client directives /directives | 3/3, 0.0% | overstated | The Astro page does not use `client:*` at all (Astro 7.5.3 without a UI framework cannot); the twin is a hand-written custom element `site-dir-counter`, so the row compares Bloodstro against a re-implementation, not against Astro. Rendered text differs by whitespace (`- 0 +` vs `-0+` in innerText, buttons spaced differently), DOM differs (`bloodstro-island` wrappers vs `site-dir-counter`). Behavior: all six counters count identically in Chromium. The README of the check admits this; the home table says "Every page below has an Astro 7.5.3 twin". | demo-agent |
| Route priority /routes | 10/10, 0.2% | correct | Text, DOM skeleton equal at both sizes; every URL answered by the same file. At 390px the table overflows (scrollWidth 440) identically on both twins. | design-agent (overflow) |
| Pagination /paginate | 5/5, 0.2% | correct | Equal text and DOM; next/prev walk works on both. | none |
| i18n /hello | 4/4, 0.0% | overstated | Static pages equal, switcher works. "fallback" is verified only on server builds; on the static build the page's own `/fr/about` link 404s on both twins. At 390px `<dd>` overflows (scrollWidth 467) on both. | demo-agent / design-agent |
| Scripts /scripts | 3/3, 0.0% | correct | Spill, Spill, Mop give 24 then 0 on both; text and DOM equal. | none |
| Data collections /data | 3/3, 0.0% | correct | Text, DOM equal at both sizes. | none |
| Styles /styles | 2/3, 1.5% | correct (red is honest) | `/styles` equal; the `.html` page fails as listed (FRAMEWORK_BUGS #19). The 1.5% diff comes from the old viewport-only screenshot; my full-page diff of `/styles` is 0.00%. | compiler-agent |
| Markdown hooks /hooks | 3/3, 0.0% | correct | Text, DOM equal; ids and wrapped table equal. | none |
| Fonts /fonts | 3/3, 0.0% | correct | Equal. The check masks hashes; fine. | none |
| Slots /slots | 2/2, 0.0% | correct | Equal. | none |
| Gallery /gallery | 5/5, 0.4% | overstated | Facts equal, but my full-page diff is 0.95% desktop and 1.59% mobile (bbox y 348-2478), larger than the 0.4% shown. Cause not isolated (image encoding of the two encoders). At 390px a `<code>` overflows (422 px). | content-agent / design-agent |
| Sitemap index | 3/3 byte-equal | wrong on the current dists | `sitemap-index.xml` is equal. `sitemap-0.xml`: Bloodstro 4863 bytes (65 URLs incl. 6 `/docs/*`) vs Astro 4453 bytes (59 URLs); `cmp` differs at byte 1783, on demo-conf/dist AND demo/dist vs astro-conf/dist-static AND astro/dist-static. The recorded 07:35:09 result of `demo_sitemap` is 3/3, so either the check ran on a build without /docs or the check does not compare what it says. Needs a re-run and an explanation. | demo-agent |
| Docs theme /docs | 6/6, n/a | overstated | Works: tabs click+arrow, search finds heading, no console errors, no overflow at 390. But there is no Astro twin: the check asserts the author's reading of Starlight, so "parity" is untested. The home text "Every page below has an Astro 7.5.3 twin" is false for this row, and `/docs` is a dead link on the Astro twin's home table (404 in `astro/dist-static`). | demo-agent |
| Server build from any cwd | 1/3 | correct (red is honest) | Not re-run (needs a build). | platform-agent |
| Env footer | 1/1, 0.0% | overstated | Checks 5 pages (`/ /about /blog /data /styles`), not "every footer". Footer text equal on all pages I loaded. The 0.0% is the diff of the home page, which differs by 5.45% over the full page because of the table. | demo-agent |
| Cookies and CSP /cookies | 6/6 | correct | Counter 2,3 on reload and reset link identical on both server builds; screenshots differ 0.17% only by visit count. Astro twin's own inline theme script is blocked by its CSP (console error on every page of the Astro server build); Bloodstro has none. | none |
| Server island /island | 4/4 | correct | Same greeting after swap on both; main DOM differs by one `<script>` (Astro's island loader). | none |
| Session /session | 4/4 | correct | Count 2 after reload, same three links. | none |
| Live collection /live | 5/6 | correct (red is honest) | `?t=fail` message: Bloodstro `blood bank offline`, Astro `Unexpected error loading collection bank: blood bank offline`. On the Astro twin the inline-style bars are blocked by its CSP (5 console errors), so the 0.6% diff hides that the twin renders without bars while Bloodstro shows hatched bars (see review-live-*.png). | content-agent (error text), demo-agent (twin CSP) |
| Route cache /cache | 3/4 | correct (red is honest) | Button log equal (`HIT`, `MISS`). Check description names `src/pages/api/time.json.blood`; the file is `ondemand/pages/api/time.json.blood`. The browser sub-check depends on the cache being warmed by the previous sub-check. | rt-agent |

### Defects found that no row covers
| area | finding | repro | owner |
|---|---|---|---|
| client router + islands | After Back/Forward, Bloodstro islands throw `TypeError: Cannot read properties of null (reading 'textContent')` in `_bs/bloodstro-islands.*.js:1:3002` (`document.getElementById("bs-islands").textContent`, the `#bs-islands` JSON is missing on the restored page). The counter and Theme button are dead. Astro twin works. | `/about` -> click Blog -> Back -> click `+` (counter stays 0) and Theme (no change); 2 console errors. Probe `pr_bf.mjs`. | platform-agent (islands/**) |
| theme after soft navigation | On both twins `data-theme` is dropped by a client-router navigation (localStorage keeps `light`, `<html>` loses it). Next Theme click then differs: Bloodstro goes to `dark`, Astro to `light`. | Home: Theme (light), click About, `dataset.theme` is null; click Theme. | demo-agent (ThemeToggle on both twins) |
| `/posts/*` redirects | Bloodstro generates 12, Astro 14: the two `.mdx` posts under `src/pages/blog/*.mdx` are not covered. Canonical in the redirect page is `/blog/x` on Bloodstro vs `https://fieldnotes.example/blog/x` on Astro. | `ls dist/posts` on each; `curl /posts/why-static-first` | rt-agent (redirect generation), compiler-agent (canonical) |
| RSS | `/rss.xml` has no row and is not equal: Bloodstro 6126 bytes (pretty-printed, adds `atom:link`, `language`, `content` ns, links without trailing slash), Astro 5487 bytes (compact, links `/blog/x/` with trailing slash). `content_rss` 2/2 claims byte-equality with `@astrojs/rss` for fixtures; the demo does not pass the options that make it so. | `curl /rss.xml` on both | content-agent |
| header | Bloodstro sends `Content-Type: text/html; charset=utf-8`, Astro `text/html`; static assets differ in Cache-Control (3600 vs 0) and Bloodstro compresses. No check compares headers although the home text says "HTML text, headers and behavior". | `curl -I` on 4473 and 4472 | rt-agent |
| stale home table | demo/dist at 07:24 showed 76/81 and no Docs row while the Astro twin showed 82/87; port 4321 serves a third, older copy. After the 07:35 rebuild both match (82/87). | `curl 4321/` | demo-agent |
| screenshot method | `shot.sh` and `snap.sh` capture only the first 1280x900 viewport (`--screenshot`) at desktop. Full-page diffs: home 5.45%, gallery 0.95%, about 0.12%, directives 0.02%; mobile gallery 1.59%, about 0.41%. No mobile diff exists. `ok` in `parity.json` ignores the diff entirely (`passed == total`). | `pixdiff.py` + `scripts/parity.py:ok=` | design-agent / demo-agent |
| mobile overflow (both twins) | scrollWidth at 390px: home 417 (`table.parity`), `/routes` 440 (`table.routes`), `/hello` 467 (`dd`), `/fr/hello` 451, `/gallery` 422 (`code`). Equal on both, so parity checks do not see it. | `pr_ov.mjs` | design-agent |
| dead links in static builds | Home links to `/cookies /island /session /live /cache` (404 in both static dists, no marker that they need a server build) and `/docs` (404 on the Astro twin). `/fr/about` 404 in static. | crawl from `/` | demo-agent |
| unreachable pages | No nav entry for any showcase; `/docs` only from the home table. | header has Home, Blog, Search, About | design-agent (Header) |

Pages in one twin only: Bloodstro-only `/docs/**` (6 pages), `/docs/search.json`. Astro-only: `/posts/callouts-in-mdx`, `/posts/mixing-components-and-data`. Everything else in the two dists matches (both have `/styles/plain`, `/gallery/notes`, `/tags/*`, `/paginate/*`, `/routes/*`). Nav links Home, Blog, Search, About all resolve on both.

## Fixes
### demo-agent
- [ ] Re-run `demo_sitemap` against the current build and fix the mismatch: acceptance: `cmp demo/dist/sitemap-0.xml astro/dist-static/sitemap-0.xml` is silent AND `demo_sitemap` fails when a `/docs` URL is injected into only one side (negative test).
- [ ] Reword the home table intro ("Every page below has an Astro 7.5.3 twin; headers...") and mark the Docs row "no twin": acceptance: text matches the rows (grep for "twin" and "headers" in index.bstro/index.astro).
- [ ] Add `/docs` to the Astro twin or hide the link there: acceptance: no 404 from a crawl of the twin home.
- [ ] Mark the five on-demand rows as "server build only" in static builds: acceptance: crawl of both static dists reaches no 404 from the home page.
- [ ] Add the two MDX posts to the redirects (or generate `/posts/*` from all posts): acceptance: `diff <(ls bs/dist/posts) <(ls astro/dist-static/posts)` is empty.
- [ ] Make `ok` in `scripts/parity.py` require `diff_permille` below a bound where a diff exists, and add full-page and 390px diffs: acceptance: gallery shows >=0.9% and the row turns red or the bound is documented.
- [ ] Browser probe for Back/Forward on `/about` and `/transitions`: acceptance: counter increments after history Back on both twins (fails today on Bloodstro).
- [ ] Fix the Theme toggle to re-apply `data-theme` after the router swap (`astro:after-swap` equivalent) in both twins: acceptance: after soft nav `dataset.theme` equals localStorage on both.
- [ ] Add a footer check over every page of the sitemap: acceptance: `demo_env` loops over the sitemap URLs.
- [ ] Add a note and an explicit non-parity label to Client directives (twin is a custom element), or add a second check against Astro's `<script>`+`astro-island` output: acceptance: row text says so.
- [ ] Fix the stale path in `demo_cache.py` (`src/pages/api/time.json.blood` -> `ondemand/pages/api/time.json.blood`) and make its browser sub-check independent of warm-up order: acceptance: it passes when run alone (`ONLY=demo_cache`).
- [ ] Fix CSP on the Astro server twin so its inline theme script and styles run, or note it: acceptance: no CSP console errors on `astro-conf` `/live` and `/island`.
### platform-agent
- [ ] Make `#bs-islands` survive a router history restore (or have islands.js tolerate its absence): acceptance: Chromium test `/about` -> `/blog` -> Back -> click `+` increments, zero console errors.
### rt-agent
- [ ] Redirect pages for `.mdx` static pages and absolute canonical like Astro: acceptance: `/posts/why-static-first` bytes equal Astro's.
- [ ] Decide header parity (`charset`, Cache-Control on assets) and test it: acceptance: a conformance check compares `content-type` for html/xml/json on both servers.
### content-agent
- [ ] Align the demo RSS output with `@astrojs/rss` (trailing slash, compact, no extra namespaces) or document the difference: acceptance: `cmp` of `/rss.xml` on both is silent.
- [ ] `?t=fail` message for live collection errors: acceptance: `demo_live` 6/6.
- [ ] Gallery: find the 0.95% full-page diff: acceptance: full-page diff of `/gallery` below 0.2% or explained by encoder difference in FRAMEWORK_BUGS.
### design-agent
- [ ] Fix 390px overflow on `table.parity`, `table.routes`, `dd`, `code` in both twins: acceptance: `scrollWidth <= 390` on `/ /routes /hello /fr/hello /gallery`.
- [ ] Add a nav or footer entry to the showcase index (e.g. "Showcase" -> home table anchor): acceptance: every page in the home table is within two clicks of any page.
### compiler-agent
- [ ] `.html` page served as written (already open, FRAMEWORK_BUGS #19): acceptance: `demo_styles` 3/3.

## Summary (worst first)
1. After Back/Forward, Bloodstro islands crash (`#bs-islands` missing); counters and Theme button die. Astro does not.
2. `sitemap-0.xml` is not byte-equal to Astro's on the current dists (6 `/docs` URLs); the recorded 3/3 does not reproduce.
3. "Client directives" is compared against a hand-written custom element, not Astro's directives; the home text says every page has an Astro twin, and Docs has none.
4. Two `/posts/*` redirects are missing in Bloodstro (MDX posts); canonical differs (relative vs absolute).
5. `/rss.xml` differs from `@astrojs/rss` output (6126 vs 5487 bytes) and has no parity row.
6. Pixel diffs are viewport-only at 1280px; full-page diffs are larger (gallery 0.95%, home 5.45%), mobile never compared, and `ok` ignores the diff.
7. Theme is lost after any router navigation on both twins; toggling afterwards differs (dark vs light).
8. 390px horizontal overflow on home, `/routes`, `/hello`, `/fr/hello`, `/gallery` on both twins; no check sees it.
9. Home links to five server-only pages and `/docs` that 404 in the static builds; no showcase page is reachable from the nav. Port 4321 serves a stale third copy.
10. Honest reds (Styles `.html`, Live `?t=fail`, Cache endpoint, cwd) are correctly red; Routes, Pagination, Scripts, Data, Hooks, Fonts, Slots, Session, Island, Cookies reproduced as correct.
