# WEIGHT progress (islands + demo bytes)

Measure: `bloodstro/islands/tools/weight.sh` (todo) / `ls -l bloodstro-demo/dist/_bs`; sizes via `gzip -9`, `brotli -q 11`.

| item | state | proof |
|---|---|---|
| lean wasm runtime ABI 2 (bs_mount + bs_event only) | done (earlier commit) | `blood test` in islands |
| cli still emits ABI 1 exports (text() = +5 KB raw) | blocked: [to:core-fix] in REQUESTS.md | `ls -l bloodstro-demo/dist/_bs/*.wasm` |
| lean loader (2.7 KB raw, 1.4 KB gz); long one kept as `assets/bloodstro-islands.full.js` | done | `tools/minify.sh /tmp/x.js && gzip -9c /tmp/x.js \| wc -c` |
| browser tests against lean (lifecycle scenarios skipped) and full | done | `test/browser/run.sh` |
