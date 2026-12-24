# Resuming Bloodstro (lead notes)

State as of 2026-12-24 ~10:05 UTC. Repo: git@github.com:entrptaher/bloodstro.git, branch `main` (local `master`).

## Where things are
- Plan and status: `PARITY_PLAN.md` (rounds 2-5 + db, per owner), `SCOREBOARD.md` (every metric vs Astro 7.5.3, owner, target).
- Agent rules: `RESUME.md` (ownership table, ports, resource rules: `bsrun` 2 slots BLOOD_JOBS=1, pathspec commits, code first / browser work only in the final visual phase with BS_VISUAL=1).
- Cross-agent requests: `REQUESTS.md`. Known gaps: `bloodstro/GAPS.md`. Demo bugs: `bloodstro-demo/FRAMEWORK_BUGS.md`.
- Reports: `ops/reports/` (parity-audit, integrations-audit, parity-review, tilde-review). Per-agent progress logs: `ops/progress/`.
- Agent briefs (paste into a new agent to restart it): `ops/briefs/` (bs-<agent>.txt plus the notes bs-*-note.txt that every agent received).
- Tools: `ops/bsrun` (copy to `_work/bin/bsrun`), `ops/snap.sh` (headless screenshot, visual phase only), `ops/status-gen.py`.
- Uncommitted work-in-progress of all agents at the time of the snapshot: branch `wip/snapshot-*` (see below). It may not compile; each agent's own files are listed in RESUME.md's ownership table.

## Agents (T3 Code delegated threads, provider kiro, model default)
Snapshot of uncommitted WIP at 10:05 UTC: branch `wip/snapshot-20261224-1005` (f550973), pushed to origin.
rt, compiler, content, build, platform, demo, db, design, compare, perf. Thread ids: `ops/briefs/bs-threads.txt` (plus db/design/compare/perf ids in the lead thread). To restart one: send it "Read /tmp/bs-<agent>.txt ..." after copying `ops/briefs/bs-<agent>.txt` to /tmp, or start a new delegate with that brief.

## Next steps when resuming
1. compiler-agent queue: inline-loader patch, partytown script, framework-island markup, rt 04-gen-fetch + 05-gen-server, prefetch config keys, content store loaded once in memory.
2. rt-agent: perf-01 minify patch, multi-worker route cache (unblocks SCORE #1), streaming SSR via Outcome.Pull.
3. perf-agent: H1 fast path, `bloodstro build --compile` (embed + mmap), --release/--lto/--pgo.
4. platform-agent: wasm islands <= 1 KB; demo-agent: plain inline theme toggle.
5. db-agent: fix db/hrana/src/hrana.blood syntax error, then the guestbook demo.
6. tilde-review B/C items per owner.
7. Visual phase (lead): BS_VISUAL=1 browser areas, screenshots, Lighthouse; then `bench/final.sh` on an idle machine (refuses otherwise), then update SCOREBOARD/home bench.
