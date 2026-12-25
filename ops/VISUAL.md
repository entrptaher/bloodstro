# Visual phase runbook (lead, once code has settled)

ZERO-GAPS #50. Nothing here runs before the lead announces the phase (RESUME.md PHASES). Driver: `ops/visual.sh` (steps below).

## Setup (done on this machine, 2026-12-25)

- `bloodstro/islands/.venv`: `python3 -m venv`, `pip install playwright` (1.66.1). Chromium 1260 (`~/.cache/ms-playwright/chromium-1260`, headless shell 1260, ffmpeg 1013) is Playwright's pinned build; `islands/.venv/bin/playwright install chromium` is a no-op while it is there. Recreate on a new machine: `python3 -m venv bloodstro/islands/.venv && bloodstro/islands/.venv/bin/pip install playwright && bloodstro/islands/.venv/bin/playwright install chromium` (`playwright install-deps chromium` or `sudo -n apt-get install` if shared libraries are missing; none were on this host). `.venv/` is in `.gitignore`.
- Lighthouse, chrome-launcher and playwright for node live in `bench/node_modules` (`lh-all.mjs`, `lh4.mjs` use Playwright's Chromium path).
- Check: `env -u DISPLAY bloodstro/islands/.venv/bin/python -c "from playwright.sync_api import sync_playwright as s; p=s().start(); b=p.chromium.launch(args=['--no-sandbox']); print(b.version); b.close(); p.stop()"` prints a version.

## What the harness guarantees (conformance/lib.py)

With `BS_VISUAL=1`, every `subprocess.run([islands/.venv/bin/python, ...])` of an area goes through `lib._browser_run`:
headless (DISPLAY and WAYLAND_DISPLAY removed), one probe at a time (flock `<run dir>/locks/browser.lock`), its own process group,
killed as a group on timeout or when its summed RSS passes `BS_BROWSER_MAX_MB` (default 3072; the failure text says so), and the
group is killed after the probe ends (no stray chrome). Tested with a 600 MB probe against a 200 MB cap (killed in 1.1 s) and a
timeout. Without `BS_VISUAL=1` browser checks are SKIPs (counted apart). `ESBUILD` is found for every area (before only two areas looked).
`lh-all.mjs`, `lh4.mjs`, `shots-all.sh` and the design scripts launch their own Chromium; `visual.sh` serialises them with
`flock $VIS_DIR/browser.lock`, and they run one after another.

## Environment

```
export PATH=$HOME/.bun/bin:$HOME/.local/bin:$HOME/.blood/bin:$PATH BLOOD_CACHE_MAX_GB=40 BS_VISUAL=1
CONF_PORT_OFFSET=9000   # ports 29000-31859 (visual-prep's offset); the lead may use 0 on an idle machine
CONF_RUN_ID=<private>   # visual.sh sets visual-<area>-<time>; a clean run deletes its dir, a failed run keeps it
NOBUILD=1               # reuse conformance/out/bloodstro; rebuild first with `bsrun bash bloodstro/conformance/run.sh` (full) or NOBUILD=
BS_BROWSER_MAX_MB=3072  # RSS cap per browser probe
BS_TIMEOUT=3000         # bsrun timeout per area (default 1200 s is too short for demo_design / demo_lighthouse)
VIS_DIR=~/.cache/bs-visual   # logs/<area>.log, lh/*.txt, browser.lock
```

Rebuild the CLI after any cli/src or rt/src change (`bsrun bash bloodstro/cli/scripts/build.sh && cp -f bloodstro/cli/out/bloodstro bloodstro/conformance/out/bloodstro`); a stale binary gives false failures.

## Order

`ops/visual.sh areas` runs these one at a time (`ONLY=<area>`), cheapest first:

1. Fixture areas: compiler_islands, compiler_transition, build_island_api (demo twin), build_dev_hmr, build_ecosystem, build_frameworks.
2. Demo areas (each builds Bloodstro demo and the Astro twin): demo_theme, demo_island, demo_scripts, demo_history, demo_transitions, demo_directives, demo_docs, demo_actions, demo_cache, demo_cookies, demo_guestbook, demo_frameworks, demo_design.
3. `ops/visual.sh shots` (screenshots and pixel diffs), then `ops/visual.sh lh4` (4 pages), then `ops/visual.sh lh-all` (every page, both twins, mobile and desktop; = area demo_lighthouse).

Override the list with `VIS_AREAS="compiler_islands demo_theme" ops/visual.sh areas`. Single area by hand:
`CONF_RUN_ID=x CONF_PORT_OFFSET=9000 BS_VISUAL=1 ONLY=compiler_islands NOBUILD=1 ops/bsrun bash bloodstro/conformance/run.sh`.

## Where results land and how to read them

| Output | Location | Read |
|---|---|---|
| Area checks | `$VIS_DIR/logs/<area>.log`; `bloodstro/conformance/out/RESULTS.md`, `FAILURES.md` (ONLY= runs write to out/, never the committed files) | `PASS/FAIL/SKIP [area] name`, last lines `== N pass, M fail, K skipped ==`. Every run adds the check `[hermetic]`. SKIP on a visual run means no Chromium found: fix before trusting counts. A FAIL with `fixture did not build` is a product build error, not a browser failure. Failed runs keep `~/.cache/bs-conformance-runs/<CONF_RUN_ID>` (fixtures, logs). |
| Parity checks per area | `$BS_DEMO_WS/results/<area>.json` (`bloodstro-demo/scripts/parity/conf.sh <area>`; `run-all.sh` = all demo areas + shots + parity.json) | `scripts/parity.py` turns them into both `parity.json` files; a row is green with passing checks and screenshot pairs differing by at most 0.5% of pixels |
| Screenshots | `_work/shots/demo-<page>-{bs,astro}-{full,390}.webp` (`shots-all.sh`, 1280 px and 390 px, reduced motion) | open pairs side by side |
| Pixel diffs | `$BS_DEMO_WS/results/shot-<page>-{full,390}.json` = `{ae, total}` (pixels with a channel difference above 13/255) | `ae/total` over 0.005 fails; taller page's extra rows all count |
| Design shots and diffs | `~/.cache/bs-design/full/<tag>/<width>/*.png`, `design/scripts/fulldiff.py <tagA> <tagB> <w>` (used by `design/tools/prunecheck.sh`, needs `SKIP_SYNC=1 design/scripts/site.sh build` first) | percentage per page |
| Lighthouse, 4 pages | `$VIS_DIR/lh/lh4-bs.txt`, `lh4-astro.txt` (`design/scripts/lh4.mjs`: pages `/`, `/blog/islands-explained`, `/showcase`, `/docs`; mobile; one JSON line per page: perf, a11y, bp, seo, cls, lcp, failing audits) | needs `~/.cache/bs-design/demo` and `astro/dist-static` built (`design/scripts/site.sh build`); Bloodstro on 4480, Astro twin on 4481 (`serve.sh`) |
| Lighthouse, all pages | area `demo_lighthouse` (`$VIS_DIR/logs/demo_lighthouse.log`): pages of the twin's sitemap + `/404.html`, both twins, mobile and desktop; checks "100 in all four categories on every page" with the first 6 offenders and their failing audit ids | the area keeps no HTML report; to keep one, run `lh-all.mjs <base> <paths>` by hand (JSON on stdout) |

## Duration

Measured on this machine (CPU shared with other agents, `NOBUILD=1`): compiler_islands 8.7 s for the 12 checks (fixture builds plus one Chromium probe). demo_* areas build the demo twice (Bloodstro and Astro): expect minutes each (not measured: the demo build is blocked by ZERO-GAPS #54). Timeouts in the code give the upper bounds: probe 120-180 s, demo_design 900 s, demo_lighthouse 7200 s per twin. Estimate for the whole phase: about 1 h for areas, 15-30 min for shots, 2-4 min for lh4, 30-90 min for lh-all. Replace with measured numbers after the first complete run.

## Dry run, 2026-12-25 (visual-prep, `CONF_PORT_OFFSET=9000`, `NOBUILD=1`, CLI of 04:58)

| Area | Result |
|---|---|
| compiler_islands | 12/12 pass (+ hermetic 1/1), headless Chromium, 8.7 s |
| demo_theme | 0/2 fail: demo fixture does not build (sitemap.blood `needs std.sys.Process`), same for build_island_api 0/3 and non-browser demo_sitemap 0/4 -> ZERO-GAPS #54, REQUESTS.md |
| harness fixed | esbuild was found only by compiler_scripts/demo_compare: a demo area run alone failed with "TypeScript in scripts needs esbuild" (now in lib.py) |

Close-out checks after every run: `pgrep -c chrome` is 0 and `ss -ltn | grep -E ':(2[0-9]|3[01])[0-9]{3}\b'` shows no leftover server of your run.
