# Conformance progress

Run: `bash bloodstro/conformance/run.sh` (ONLY=routing,urls ... NOBUILD=1 to reuse out/bloodstro). A full run writes RESULTS.md, FAILURES.md; an ONLY= run writes out/RESULTS.md, out/FAILURES.md.

## Run isolation (ZERO-GAPS #39)

Each run is hermetic, so several agents can run the suite at the same time. Every variable has a default; set them only to run side by side or to keep state.

| env var | default | meaning |
|---|---|---|
| `CONF_RUN_ID` | `<pid>-<YYYYmmdd-HHMMSS>` | names the run directory `~/.cache/bs-conformance-runs/<id>` (`[A-Za-z0-9._-]+`) |
| `CONF_RUN_ROOT` | `~/.cache/bs-conformance-runs` | parent of the run directories |
| `CONF_TMP` | `<run>/tmp` | fixture projects and Astro twins |
| `BS_WS` | `<run>/ws` | workspace of the private CLI build (run.sh) |
| `BLOODSTRO_STORE` | `<run>/store` | compile store, including its `gc.lock` flock file (the old shared store's lock gave the `/usr/bin/flock` I/O error) |
| `TMPDIR` | `<run>/tmpdir` | mktemp, node `os.tmpdir()` and tool scratch |
| `CONF_FW` | `worktree` | framework sources the fixtures compile against, copied once into `<run>/fw` (`BLOODSTRO_HOME`): `worktree` = rsync of the checkout (your uncommitted edits included), a git rev such as `HEAD` = `git archive` of that rev; then run.py re-executes that rev's own suite (areas, lib) and writes results to this checkout's `out/` (`CONF_OUT`). Use a rev when other agents have half-done edits in rt/src or areas/ |
| `BLOODSTRO_HOME` | `<run>/fw` | set it to skip the snapshot |
| `BLOODSTRO_SEED` | the checkout's `cli/out/seed` | read-only seed |
| `CONF_PORT_OFFSET` | `0` | shifts every port; the table spans 3,000 ports from `CONF_PORT_ROOT` (20000), so use 0, 3000, 6000 or 9000 (larger offsets reach the kernel's ephemeral range 32768+ and are refused) |
| `CONF_PORT_CHECK` | `1` | `0` skips the up-front busy-port check |
| `KEEP_RUN_DIR` | unset | `1` keeps the whole run directory |
| `CONF_KEEP_HOURS` | `24` | kept run directories of finished runs older than this are removed at the start of the next run |
| `KEEP_FIXTURES` | unset | keep passing fixture directories too |

- Ports: area number i (sorted file names in `areas/`) owns `20000 + CONF_PORT_OFFSET + 20*i` .. `+19`. `lib.next_port()` cycles over the first 16 for the calling area, `lib.fixed_port(area, k)` (k 0..3) gives the last 4 (the rt_* Astro twins, `_demo` servers). `RT_ASTRO_PORT`, `BS_DEMO_PORT`, `DB_*_PORT` still override. Before any build, run.py checks every port of the selected areas with `ss -ltnp` and stops with exit 3 naming the owner, e.g. `port 22701 (area transport) is in use by pid 865057 (python3 -m http.server 22701 ...)`; every server start checks again (`server did not start: port N is already in use by pid P (...)`).
- Cleanup: a run without failures removes its directory. A failed run keeps the fixtures and logs for the repro and drops the store, workspace, TMPDIR and snapshot. Leftover server children are killed by exact `--port N` argument plus a cwd inside the fixture (no `pkill -f`).
- Twins link `node_modules` as a private directory of per-entry symlinks (`lib.link_node_modules`), so astro's `.astro/data-store.json` and `.vite` caches are written inside the run, not into the shared astro-compare/node_modules.
- Outside the run directory an area only uses what `hermetic_audit.py` DECLARED lists (read-only inputs, persistent install caches such as `~/.cache/bs-build/fw-deps`, declared outputs). Every run records that as the check `[hermetic]` (one extra check in every total); `python3 conformance/hermetic_audit.py` runs it alone. Declared outputs in this directory: `RESULTS.md`, `FAILURES.md`, `out/` (RESULTS/FAILURES of ONLY= runs, `out/bloodstro`); run.sh also refreshes `cli/out/bloodstro` (worktree runs only). Outputs are replaced atomically.
- Proof (4b7cb0c, other agents active, load 4-11): `CONF_FW=4b7cb0c CONF_PORT_OFFSET=3000 ONLY=transport,urls,styles,rt_stream,rt_cache,load,http,base,redirects bsrun bash conformance/run.sh` 5 runs in a row, 184/184 each; two at once (offsets 0 and 6000, 21:50:21-21:51:51 both) 184/184 each.

| area (file in areas/) | state |
|---|---|
| render | done (40) |
| routing | done |
| urls (trailing slash, base, build.format, redirects, rewrite, 404) | done |
| styles (scoped, :global, define:vars, hoisted, set:html) | done |
| data (getStaticPaths, paginate) | done |
| markdown, mdx | done |
| endpoints, middleware | done |
| http (transport.py) | done |
| security | done |
| load | done |
| dev | done |
| REQUESTS.md posting, final run | todo |
