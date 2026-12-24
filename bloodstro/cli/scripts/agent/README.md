# build-agent helper scripts

Scripts build-agent uses to test and measure the CLI on the shared machine. They are not part of the product. Work
data (private tree, workspace, scratch projects, logs) stays in `~/.cache/bs-build/`. Each script there is a symlink to
the copy here, so this directory is the only source. Heavy commands go through `_work/bin/bsrun`.

| script | what it does |
|---|---|
| `tree.sh` | private framework tree `~/.cache/bs-build/tree`: HEAD plus build-agent's uncommitted files, so other agents' work in progress cannot break the builds |
| `round.sh` | tree, CLI build, unit tests, e2e, `compiler_check` + `build_cli` conformance |
| `round2.sh` | same without e2e, with `build_tailwind` + `build_cli` |
| `round3.sh` | tree + `rt-sitemap.py` applied to the tree's rt, CLI build, unit tests, `build_sitemap` |
| `round4.sh` | e2e + `build_cli` on the existing tree |
| `clean.sh` | clean HEAD checkout (git archive only), CLI build, `build_cli` + `build_deploy` |
| `moved.sh` | server fixture built, `dist/` moved elsewhere, project deleted, server started from `/` (content store next to the binary) |
| `ceil.sh` | memory ceiling of a blood incremental-staging patch (cli/BUILD_PERF.md "What incremental staging would win") |
| `perf-wrap.sh` + `bwrap/blood` | perf.sh with each `blood` call's CPU/RSS logged (island vs site share) |
| `isl-share.sh` | tree build + `perf.sh cold` |
| `isl5.sh`, `site1.sh` | island builds alone / one seeded site compile, for flag experiments |
| `blood-build.sh` | builds the blood compiler from `~/.cache/bs-build/blood-src` (a copy of `_ref/blood`) with a memory watchdog; not completed (see BUILD_PERF.md) |
| `flaky5.sh` | 5 consecutive test.sh runs under load |
| `devbench.py` | dev start and CSS edit latency, Bloodstro vs Astro dev |
| `round5.sh` | tree + both rt patches, CLI build, unit tests, e2e, `perf.sh devstart` with `seed-tree` |
| `restart-ab.sh` | dev restart timing, CLI with dev.blood at HEAD vs the tree (`PROD=1`: a production build before each) |
| `devprof.sh` | `--self-profile` of the dev site compile on a fresh copy of a seed database |
| `gcdbg.py` | the store-GC sequence of `build_cli`, printing each condition |

External tools the checks expect: `~/.cache/bs-build/bin/tailwindcss` (standalone v4.3.5) and
`~/.cache/bs-build/lcss/node_modules/lightningcss-cli/lightningcss` (`npm install lightningcss-cli@1.33.0` in that
directory), plus the Astro twins `~/.cache/bs-build/astro-tw` and `astro-fw` (node_modules symlinked from astro-compare).

## Open items (build-agent, 2026-12-24)

- rt-agent: apply `cli/scripts/patches/rt-sitemap.py` and `rt-precompress.py` (REQUESTS). Until then a config with
  `sitemap:` or `precompress:` does not compile. Then run `ONLY=build_sitemap` and e2e on HEAD.
- SCOREBOARD #15 dev start (cold 14.3-15.1 s vs Astro 3.29 s): needs on-demand routes from compiler-agent (REQUESTS
  "DEV START"); then wire a two-step first start in dev.blood. Measure with `perf.sh devstart` and a fresh seed.
- When perf-03 is applied: `--compile` always precompresses (`|| !compile_to.is_empty()` in cmd_build).
- compiler-agent: the gen.blood half of `islands/patches/platform-page-modules.py`; then re-measure the island CPU share
  (tilde-review item 2, 2.80 s against the 2 s target) with `perf-wrap.sh cold`.
- perf-03 (`--compile`) waits on rt-agent's perf-02.
- Not started: Solid SSR with `hydratable: true`, cold CPU under 10 s, dev content watcher (tilde-review build-agent).
