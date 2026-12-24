# brotli_encode (vendored)

Brotli encoder in pure Blood, from https://github.com/arch-fan/blood-brotli, version 0.2.0 (commit c903446), MIT license
(`LICENSE`; `LICENSE.brotli` carries the Brotli Authors' MIT notice). Copied unchanged except:
- `package.blood` is reduced to name, version and `caps: []` (upstream's `test_deps`/`batches` need Blood 0.0.22 manifest features and the `brotli` test package);
- the `*_tests.blood` files are left out (they decode with `pkg/brotli`; run them in the upstream repository).
Needs no capabilities. `blood check` passes on Blood 0.0.19.
Measured on the demo's `dist/client` (56 text files, 3,534,151 bytes): this encoder at level 11 gives 249,494 bytes, the previous
`bloodstro.extras.compress.brotli` 299,678 bytes (-16.7%), Google's `brotli -q 11` 248,790 bytes (+0.3%); all outputs decode with `brotli -d`
to the original bytes. It takes 2.1 s for those files (the old encoder 54 ms): build time only.
Use: `brotli_encode.compress(data)` (level 11, 4 MiB window), `compress_level(data, n)`.
