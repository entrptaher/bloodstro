# extras progress

Blood tests: `bash scripts/standalone.sh test extras` (49 tests). Browser: `test/browser/run.sh` (21 tests).
Lint: `bash scripts/standalone.sh lint extras` (warnings are intentional `catch { _ => fallback }` arms; no errors).

| Module | State | Proving command |
|---|---|---|
| i18n (`src/i18n.blood`) | done | `scripts/standalone.sh test extras/src/i18n_tests.blood` |
| env (`src/env.blood`) | done | `scripts/standalone.sh test extras/src/env_tests.blood` |
| security: CSP builder + hashes, header preset, ETag, cache-control | done | `scripts/standalone.sh test extras/src/security_tests.blood` (hashes checked against openssl) |
| cookies | done | `scripts/standalone.sh test extras/src/cookies_tests.blood` |
| HTML minifier | done | `…test extras/src/minify_tests.blood` and `scripts/corpus.sh <dist>` then `python test/minify_verify.py` (Chromium innerText/title/tags identical on 44 pages) |
| gzip | done | `…test extras/src/compress_tests.blood`, `scripts/corpus.sh` (verified with `gzip -d`) |
| brotli encoder | done, ratio gap (see GAPS) | same; output decoded by `brotli -d` and `pkg/brotli` |
| precompress_dir | done | compress_tests "precompress_dir…" |
| image optimizer (`src/img.blood`) | done (no AVIF, lossless webp only) | `…test extras/src/img_tests.blood`; `-k measure --show-output` for numbers |
| Code wrapper | done | `…test extras/src/code_tests.blood` |
| client router JS | done | `test/browser/run.sh` (14 router scenarios, size gate < 3072 B gzip) |
| prefetch JS | done | `test/browser/run.sh` (7 prefetch scenarios incl. Save-Data) |
