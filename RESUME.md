# Rules for every Bloodstro agent (sessions have been shut down 3 times)

- Commit after every verified step: `git -C /home/ubuntu/dev add <your dirs> && git commit -qm "<area>: <msg>"`. Never `git add -A`.
- Keep your progress file current (path given in your prompt): each item done/partial/todo + the command that proves it.
  On start, READ it first and continue from it. Do not redo finished items.
- Before starting servers, pick a port unique to your agent (given in your prompt) and kill only your own processes by PID.
  Never `pkill -f` a pattern that could match other agents' processes or your own shell.
- GIT: the index is SHARED by all agents. Commit only your paths with `git commit -m "<msg>" -- <path> <path>` (pathspec form) and never rely on `git add` then a bare `git commit` (it sweeps up other agents' staged files). Do not leave files staged.
- REUSE FIRST (user rule): before building a subsystem, check ops/reports/reuse-plan.md and existing Blood projects (_ref/blood pkg/*, apps/*, examples/*, and community projects). Prefer adopting/porting proven code over writing from scratch. Only reuse code under permissive or weak-copyleft licenses (MIT, Apache-2.0, BSD, ISC, MPL-2.0, zlib, Unicode, CC0); NEVER GPL/LGPL/AGPL; unlicensed code is study-only. Every reused file keeps its copyright header and gets an entry in THIRD-PARTY-NOTICES.md (repo root) in the same commit.
- GEN.BLOOD FAST LANE (to unblock the compiler-agent queue): any agent with a self-tested, idempotent patch script for cli/src/gen.blood (or another compiler-agent file) may apply it itself: `flock /tmp/gen-blood.lock bash -c '<apply script>; <run its own conformance area + cli unit tests via bsrun>; git commit -m "<area>: apply <patch> to gen.blood (fast lane)" -- cli/src/gen.blood <its files>'`, then mark its REQUESTS.md line DONE and notify compiler-agent, which stays the owner and reviews after the fact. compiler-agent takes the same lock while editing gen.blood. Never edit gen.blood without the lock.
- PHASES (user decision): FIRST finish the code properly; browser work comes LAST. Until the lead announces the visual phase: do not start Chromium/Playwright, screenshots, pixel diffs or Lighthouse. Prove behavior with unit tests, HTTP + HTML checks, and the existing non-browser conformance areas; areas that need a browser must skip cleanly unless BS_VISUAL=1 (the lead runs them once at the end, one at a time). Go slower and get it right: fewer, more careful builds.
- NEVER run `blood cache prune`/`blood cache clean` (it ignores --db and wipes the shared ~/.cache/blood for every agent; incident 06:20). Store GC is build-agent's bloodstro code only.
- DISK I/O (the host hit 75% I/O pressure; /tmp is a RAM tmpfs that was 79% full of old agent workspaces):
  * Never put workspaces, stores, snapshots or e2e dirs in /tmp. Use ONE persistent dir per agent: ~/.cache/bs-<agent>/ (set E2E_TMP, XDG_CACHE_HOME, BS_WS etc. under it).
  * Reuse that workspace and its Blood store between runs. Do not `cp -a`/`rm -rf` a whole repo snapshot or store per test run; sync only changed files (`rsync -a --delete <src> <dst>` of your owned dirs).
  * Run the narrowest check that proves your step (one unit-test package, one conformance area via ONLY=). Run the full test.sh only right before a commit, under the flock.
  * Delete your own scratch outputs at the end of each step; never touch other agents' dirs.
- Transient Blood store error "source was superseded by a newer owner" = another agent building; retry after a few seconds.
- PATH: `export PATH=$HOME/.blood/bin:$PATH`. Plan: /home/ubuntu/dev/CONTRACT.md. Gaps: append to bloodstro/GAPS.md.
- Nothing faked; every claim has a proving command.

- Git identity is set in repo config (Md. Abu Taher). Never pass --author or change git config.
- CPU/RAM (16 cores, 32 GB since the 2026-12-24 move): run EVERY blood build/test/e2e/conformance command through `/home/ubuntu/dev/_work/bin/bsrun <cmd>` (6 machine-wide slots, waits if RAM < 1.8 GB, nice 15, BLOOD_JOBS=2 forced, 20 min timeout via BS_TIMEOUT). Do NOT use `flock /tmp/bloodstro-build.lock` directly any more. One bsrun at a time per agent. Never leave background servers/builds running after a step. No benchmarks (lead runs them at the end on an idle machine).

## Agents and ownership (parity round 2; see PARITY_PLAN.md for the exact file lists)
| agent | owns | progress | ports |
|---|---|---|---|
| rt-agent | bloodstro/rt/**, extras wiring into rt, conformance/areas/rt_*.py | PARITY_PLAN.md runtime | 4400-4409 |
| compiler-agent | bloodstro/cli/src/{parse,codegen,gen,css,front,ast}.blood + tests, conformance/areas/compiler_*.py | PARITY_PLAN.md compiler | 4410-4419 |
| content-agent | bloodstro/content/**, extras/src/{img,code}*, conformance/areas/content_*.py | PARITY_PLAN.md content | 4420-4429 |
| demo-agent | bloodstro-demo/**, astro-compare/src/** (the Astro twin), conformance/areas/demo_*.py | PARITY_PLAN.md round 3 demo | 4440-4449 |
| platform-agent | cli/src/{project,scaffold,integrations,adapters}.blood (new files ok), islands/**, conformance/areas/build_{config,integrations,deploy}.py | PARITY_PLAN.md round 3 platform | 4450-4459 |
| db-agent | bloodstro/db/** (new), conformance/areas/db_*.py | PARITY_PLAN.md round 5 db | 4460-4469 |
| design-agent | design/**, bloodstro-demo/src/{styles,components}/**, bloodstro-demo/public/**, astro-compare/src/styles/**, astro-compare/public/** | _work/progress-design.md | 4480-4489 |
| compare-agent | bloodstro-demo/src/pages/compare/**, astro-compare/src/pages/compare/**, bloodstro-demo/scripts/compare/**, bloodstro-demo/src/data/compare/**, conformance/areas/demo_compare.py | _work/progress-compare.md | 4490-4499 |
| perf-agent | rt/src/{embed,fastpath,static_serve}*.blood (new), cli/src/compile.blood (new), bench/**, conformance/areas/perf_*.py | _work/progress-perf.md | 4500-4509 |
| build-agent | cli/src/{main,build,islands,util,post,dev}.blood (performance + CLI), cli/scripts, cli/fixtures, workspace.blood, package.lock, STATUS.md, conformance/areas/build_*.py | PARITY_PLAN.md build | 4430-4439 |

Cross-agent requests: append to /home/ubuntu/dev/REQUESTS.md as `- [to:<agent>] [from:<agent>] <request>`; read it at start and between steps; mark handled lines `DONE:`.
Shared-file rule: if your item needs a file another agent owns, post a request with the exact patch; do not edit it.
Test runs: `nice -n 10 bash bloodstro/cli/scripts/test.sh` must stay green before every commit (236 unit + 211 e2e at round start); conformance must stay 449/449 for existing checks.

- Never delete or prune `~/.cache/blood` (blood's global package cache, shared by every agent): no `blood cache prune`, no `rm` under it. On 2026-12-24 8 of its 19 packages vanished and fresh workspace builds failed for everyone.
- Disk budget: each agent keeps its ~/.cache/bs-<agent> folder under 2 GB. Delete your own e2e, ws and perf copies once a check is done, keep one private store and prune it (`bloodstro cache prune --max-size 1G` with your BLOODSTRO_STORE). Never touch other agents' folders, ~/.cache/blood or the shared ~/.cache/bloodstro/store (the lead prunes that).
- Never commit a library change that needs a matching gen.blood or codegen.blood change without that change in the same push. 3886175 (rt streaming) broke every HEAD site build for about an hour until patch 08 landed in 9ceaf40.
- Never build the Blood compiler itself (`blood.drive.main`, _ref/blood) while other agents run. It peaked at 5 GB RAM+swap on 2026-12-24 and was killed. The lead runs it in the idle window.
- STALE CLIs: bloodstro/cli/out/bloodstro and bloodstro/conformance/out/bloodstro are build products; after ANY change to cli/src (gen.blood, codegen, dev) or rt/src rebuild them, or an agent runs a binary without e.g. bloodstro.rt.FdSys. One line: `_work/bin/bsrun bash bloodstro/cli/scripts/build.sh && cp -f bloodstro/cli/out/bloodstro bloodstro/conformance/out/bloodstro` (or `bsrun bash bloodstro/conformance/run.sh`, which rebuilds both).
- CONFORMANCE RUNS ARE HERMETIC (ZERO-GAPS #39; table in bloodstro/conformance/PROGRESS.md "Run isolation"): each run uses ~/.cache/bs-conformance-runs/$CONF_RUN_ID (default <pid>-<time>) for fixtures (CONF_TMP), BS_WS, its own BLOODSTRO_STORE (+ gc.lock), TMPDIR, logs and a framework snapshot (CONF_FW=worktree default, or CONF_FW=HEAD/<rev> to test committed code only, unaffected by other agents' half-done edits); removed after a clean run. Ports: 20000 + CONF_PORT_OFFSET + 20 per area; give a concurrent run CONF_PORT_OFFSET=3000/6000/9000. A busy port stops the run up front naming the owner pid. Do not set CONF_TMP/BS_WS/BLOODSTRO_STORE to shared paths for conformance.
