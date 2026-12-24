# Parity tools (demo checks, screenshots, the home page's parity table)

```
scripts/parity/run-all.sh             # every demo_*.py check, every screenshot pair, then src/data/parity.json (both twins)
scripts/parity/run-all.sh demo_data   # only these checks (screenshots and the table are always refreshed)
scripts/parity/conf.sh demo_data      # one check -> $BS_DEMO_WS/results/demo_data.json
scripts/parity/shots-all.sh           # full-page 1280/390 px pairs -> _work/shots/demo-<page>-{bs,astro}-{full,390}.webp + results
python3 scripts/parity.py             # results -> both repo parity.json files (default workspace or --write; else $BS_DEMO_WS/parity.json)
```

Environment: `BS_DEMO_WS` (workspace, default `~/.cache/bs-demo`; use your own), `BS_DEMO_PORT` (first of 5 ports, default 4440;
use your agent's range), `BLOODSTRO` (CLI under test). The checks copy only git-tracked files of `bloodstro-demo` and
`astro-compare` (commit or `git add` new files first). The client-directives twin needs `astro-compare/directives-twin/setup.sh`
once per workspace (`setup.sh $BS_DEMO_WS/astro-directives`). A row is green when its checks pass and, with a twin, every
screenshot pair differs by at most 0.5% of the pixels (`BOUND_PERMILLE` in parity.py).
