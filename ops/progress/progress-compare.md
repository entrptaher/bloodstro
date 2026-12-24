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
| referee: /compare/score + _work/score.json | done (257a3a9, 8fdc959, 87653c1; data 5e618ee) | score.py: 19 SCOREBOARD rows from weight.json/manifest (7-11, measured at 79737e6), bench/results at HEAD (earlier run 2026-12-23 until final.json exists; final.json paths as in bench/export.py), parity.json and PARITY_PLAN.md at HEAD. Now: Bloodstro 8, Astro 5 (7 script, 8 requests, 11 static folder, 12 cold build, 13 build RAM), split 1 (15 dev), tie 1 (16 Lighthouse perf of / only), not yet 2 (17, 18), not measured 2 (3, 19). demo_compare 9/9 |
| tilde review (_work/tilde-review.md) | nothing to do | section '### compare-agent / design-agent' lists nothing; no [~] plan line is compare-agent's (grep PARITY_PLAN.md) |
| demo_compare 3/7 report | fixed (7ce0dbb, 32cd04d) | stale 09:39 result of the old check; CLI pinned for weights; 9/9 with BLOODSTRO=bs-demo CLI and _demo imported |
| CLI from the weights commit | done (9dc5fb3, data 2bbe743+ae843d4, afb4009) | ~/.cache/bs-compare/cli/af022b3/bloodstro built from git archive af022b3; manifest weights_cli=af022b3; demo_compare 9/9 with BLOODSTRO=bs-demo CLI + _demo imported |
| save note (/tmp/bs-save-note.txt) | done | all compare-agent paths committed (git status clean at afb4009+); ~/.cache/bs-compare holds only regenerable build workspaces, logs and the per-commit CLI cache; no WIP outside the repo |
| best-Astro referee | done (39b37d3) | score.py METRICS: best Astro variant per row from final.json (site keys astro*, ssr variants, optional best_astro override), Node column kept; score_test.py 11/11; demo_compare 9/9; field names requested from perf-agent (REQUESTS.md) |
| codegen size: no compiled-in source text | done (see commit "read their JSON at render time") | generated `.bloodstro/gen/site/**/*.blood` of the demo: 418,668 -> 297,561 B (-121,107); /compare pages' generated files 163,802 -> 42,695 B (tree 57,232 -> 3,975; weight 60,688 -> 18,681; index 19,032 -> 5,926; score 18,256 -> 5,519; [slug] 8,594 unchanged, it already used a data collection). `diff -r` of dist/compare before/after (same CLI af022b3, same framework): identical incl. .br/.gz. Measured on ~/.cache/bs-compare/demo = git archive HEAD (shared machine). |
| score rows 7/8 notes | done (852d92e, 556cfa9, 6dd8230, f8b4a23) | strict rule kept; notes name losing/equal pages; bug fixed: the parity row with an empty link (React and Tailwind) was weighed as a second home page (19 -> 18 pages; all-pages script 71.9 -> 64.6 KB); build.sh builds exactly HEAD; demo_compare 9/9 |
| referee regen at HEAD (lead) | blocked | HEAD d8d6011 demo build fails (build_pages needs Stream since 9ceaf40); fix verified in my workspace, requested from demo-agent/compiler-agent (fe2d402); sources refreshed to d8d6011, weights still 556cfa9; seed per commit added (3f11085) |
| referee regen at HEAD fa5636c | done (4b4dad0) | clean HEAD build (CLI + fresh seed from fa5636c); #7 split, #8 split (4/82 vs 4/77), #9 Bloodstro (5,836 vs 5,904 B), #10 Astro (2,782 vs 2,671 B), #11 Astro (1501 vs 1129 KB), #12/#13 Astro (bench 2026-12-23); demo_compare 9/9 |
