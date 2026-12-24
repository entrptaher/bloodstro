# Parity tools (demo checks, screenshots, the home page's parity table)

```
scripts/parity/run-all.sh             # every demo_*.py check, every screenshot pair, then src/data/parity.json (both twins)
scripts/parity/run-all.sh demo_data   # only these checks (screenshots and the table are always refreshed)
scripts/parity/conf.sh demo_data      # one check -> $BS_DEMO_WS/results/demo_data.json
scripts/parity/shots-all.sh           # full-page 1280/390 px pairs -> _work/shots/demo-<page>-{bs,astro}-{full,390}.webp + results
scripts/parity/fw-refresh.sh          # CLI under test built from committed HEAD into $BS_DEMO_WS/fw (results record its HEAD)
python3 scripts/parity/weigh.py D A   # requests and brotli script per page, Bloodstro dist D vs Astro dist-static A
python3 scripts/parity.py             # results -> both repo parity.json files (default workspace or --write; else $BS_DEMO_WS/parity.json)
```

Environment: `BS_DEMO_WS` (workspace, default `~/.cache/bs-demo`; use your own), `BS_DEMO_PORT` (first of 5 ports, default 4440;
use your agent's range), `BLOODSTRO` (CLI under test). The checks copy only git-tracked files of `bloodstro-demo` and
`astro-compare` (commit or `git add` new files first). The client-directives twin needs `astro-compare/directives-twin/setup.sh`
once per workspace (`setup.sh $BS_DEMO_WS/astro-directives`). A row is green when its checks pass and, with a twin, every
screenshot pair differs by at most 0.5% of the pixels (`BOUND_PERMILLE` in parity.py).

The framework pages (`/react`, `/tailwind`, demo_frameworks) need `astro-compare/frameworks-twin/setup.sh` once per workspace: the
twin with @astrojs/react and @tailwindcss/vite in `$BS_DEMO_WS/astro-fw`, the tailwindcss binary in `$BS_DEMO_WS/bin` and
lightningcss-cli in `$BS_DEMO_WS/lcss`, all at the twin's versions. `conf.sh` gives the db tool a private workspace and store
(`$BS_DEMO_WS/dbws`, `dbstore`, `store/dbtool`) so a server build never picks up another agent's working-tree bsdb.

Disk (RESUME rule): keep `$BS_DEMO_WS` under 2 GB. Scratch from one-off runs (e2e/unit workspaces, perf.sh workdirs, compare
builds, old `fw-<head>` CLI trees) can be deleted after the run; never prune `~/.cache/blood` or the shared store
(`$BS_DEMO_WS/store` links into it; only its `dbtool/` is private).

