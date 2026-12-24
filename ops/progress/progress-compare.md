# compare-agent progress

Workspace ~/.cache/bs-compare/ (demo, astro, fw, head-src, conf-*). Heavy steps through bsrun only, one at a time. No browser until the visual phase.
Regenerate weights: `cd bloodstro-demo && /home/ubuntu/dev/_work/bin/bsrun scripts/compare/build.sh` (git archive HEAD of demo, twin, framework; builds both; measures).
Refresh sources only (cheap, demo build hook): `python3 scripts/compare/snapshot.py` (HEAD files, keeps weights).
Check: `cd bloodstro/conformance/areas && BLOODSTRO=/home/ubuntu/dev/bloodstro/cli/out/bloodstro /home/ubuntu/dev/_work/bin/bsrun python3 -u -c "import sys; sys.path[:0]=['..','.']; import lib, demo_compare as d; [s.run() for s in d.suites()]"`

| item | state | proof |
|---|---|---|
| round 1: /compare pages, tree, weight, snapshot, demo_compare | done (dbeeb9b .. 666263e) | |
| L1 summary chart on /compare/weight (script + requests per page, solid bars) | done (acef6c4) | weight.json bs/astro_script_pct, req_pct; text equal in both twins (demo_compare same-text test) |
| L2 history line | done (acef6c4, f13dbcc) | history.json: dbeeb9b, b9035c5 7.9 KB median script; 550f34a, 532fd01, 9bec3b8 5.7 KB; demo_compare history test |
| L3 server build (on-demand pages) weights | todo | waits for rt/perf work (lead) |
| L4 check tolerant of other agents' edits | done (233fd8d, 0e35973) | source_commit + weights_commit; demo_compare 8/8 at 0e35973 |
| screenshots | deferred | visual phase (lead) |
