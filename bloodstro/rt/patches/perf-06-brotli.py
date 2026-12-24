#!/usr/bin/env python3
"""perf-agent: bloodstro.extras.compress.brotli() uses the vendored blood-brotli encoder (bloodstro/vendor/brotli_encode, MIT +
Brotli Authors/Dropbox notices in THIRD-PARTY-NOTICES.md): level 11, 4 MiB window; on the demo's dist/client the .br bytes are -16.7% and
within 0.3% of `brotli -q 11` (conformance area perf_compress). The sources are copied into extras/src/brotli_encode (own namespace
`brotli_encode`), so no new workspace member and no change to the generated workspace is needed; re-run after updating the vendor dir.
usage: python3 perf-06-brotli.py <bloodstro dir>   (idempotent)"""
import sys, pathlib, shutil
root = pathlib.Path(sys.argv[1])
src = root / "vendor/brotli_encode"
dst = root / "extras/src/brotli_encode"
if dst.exists():
    shutil.rmtree(dst)
(dst / "encoder").mkdir(parents=True)
shutil.copy2(src / "lib.blood", dst / "lib.blood")
for f in (src / "encoder").glob("*.blood"):
    shutil.copy2(f, dst / "encoder" / f.name)
for f in ("LICENSE", "LICENSE.brotli"):
    shutil.copy2(src / f, dst / f)
(dst / "README.md").write_text("Copy of bloodstro/vendor/brotli_encode (blood-brotli 0.2.0, MIT). Do not edit here: change the vendor directory and run rt/patches/perf-06-brotli.py.\n")
p = root / "extras/src/compress.blood"
s = p.read_text()
old = "pub fn brotli(input: [u8]) -> Vec<u8> { brotli_with(input, BrotliOptions {}) }"
new = "pub fn brotli(input: [u8]) -> Vec<u8> { brotli_encode.compress(input) }\n\n/// The previous single-strategy encoder (about 20% larger output); kept for its tests and `BrotliOptions`.\npub fn brotli_legacy(input: [u8]) -> Vec<u8> { brotli_with(input, BrotliOptions {}) }"
if "brotli_encode.compress" in s: print("compress.blood already applied")
else:
    assert old in s, "compress.blood pattern not found"
    p.write_text(s.replace(old, new)); print("compress.blood applied")
