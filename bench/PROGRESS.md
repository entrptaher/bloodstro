# bench progress (resumed session)
- [done] oha installed to bench/tools/oha (github release binary, sha256 recorded in results)
- [todo] 1 nginx root cause  2 dev edit latency  3 cold/warm  4 repeats/pinning  5 oha+mixed  6 SSR proof  7 versions  8 render.py  9 final.sh
- [done] devreload.mjs (Playwright reload event); finding: bloodstro dev restarts server, ~1.0-1.2 s warm edit->served (old 2.5ms bogus); astro ~0.55 s, WS full-reload
- [done] findings: cold build was not cold: shared ~/.cache/blood (pkgs, objs, k2-std) not cleared by old clean; XDG_CACHE_HOME redirect works (11.4s -> 24.6s). oha 1.17.0 binary in tools/. Next: write final.py (new harness), final.sh, render.py
