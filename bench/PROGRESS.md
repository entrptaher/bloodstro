# bench progress (resumed session)
- [done] oha installed to bench/tools/oha (github release binary, sha256 recorded in results)
- [todo] 1 nginx root cause  2 dev edit latency  3 cold/warm  4 repeats/pinning  5 oha+mixed  6 SSR proof  7 versions  8 render.py  9 final.sh
- [done] devreload.mjs (Playwright reload event); finding: bloodstro dev restarts server, ~1.0-1.2 s warm edit->served (old 2.5ms bogus); astro ~0.55 s, WS full-reload
- [done] findings: cold build was not cold: shared ~/.cache/blood (pkgs, objs, k2-std) not cleared by old clean; XDG_CACHE_HOME redirect works (11.4s -> 24.6s). oha 1.17.0 binary in tools/. Next: write final.py (new harness), final.sh, render.py
- [partial] final.py/final.sh/render.py written; debugging with QUICK=1 runs
- [done] findings so far (all measured, see results/final.json when final run completes):
  * static 187k vs 137k: old harness ran each site once at different times (16:06 vs 17:27) with other agents compiling; nginx unpinned, 4 workers, no open_file_cache; `33 KB` is whole-page weight (wasm+js), wrk only fetches the 5-7 KB HTML.
  * dev edit ~0 s was wrong: current bloodstro dev rebuilds+restarts (~1.0 s warm, ~15 s first); old number came from an older CLI/poller that swallowed connection errors.
  * cold build was not cold: ~/.cache/blood (objs, k2-std) and /tmp store were not cleared -> now private BLOODSTRO_STORE + XDG_CACHE_HOME (seeded with pkgs only).
  * /tmp is tmpfs and fills up (errno 122 build failures) -> store/xdg moved to bench/work/.
- [done] final.py: private snapshots of both sites (design-site edits astro-compare/src), interleaved A/B load, wrk lua mixed workload, oha, SSR proof endpoint, dev poll + Playwright
- [todo] full (non-QUICK) final.sh run, commit RESULTS.md/results/final.json, README rewrite, request notes
- [WAITING] lead aborted non-quiet run; results discarded. Waiting for GO, then ./final.sh once
