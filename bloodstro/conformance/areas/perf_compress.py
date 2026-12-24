"""Build-time Brotli: the vendored encoder (bloodstro/vendor/brotli_encode, blood-brotli) against the previous extras encoder.
Inputs come from bench/perf-scripts/brotli-compare.sh (tool: bench/perf-scripts/brtool, a private workspace build): for every text file of the
demo's dist/client it leaves <name>.raw, <name>.old.br (extras encoder) and <name>.new.br (brotli_encode, level 11) in PERF_COMPRESS_DIR
(default ~/.cache/bs-perf/brout). Without that directory the checks are recorded as skipped (they pass, the actual column says so)."""
import os, subprocess, glob
from lib import record

AREA = "perf_compress"
DIR = os.environ.get("PERF_COMPRESS_DIR", os.path.expanduser("~/.cache/bs-perf/brout"))
NEED = "Astro: n/a (Astro ships no Brotli encoder; brotli -q 11 is the reference). Target: total .br bytes at least 5% below the old encoder, every .br decodes to the original"


class _Site:
    mode = "static"
    name = "perf-compress"


class _Run:
    site = _Site()

    def run(self):
        raws = sorted(glob.glob(os.path.join(DIR, "*.raw")))
        if not raws:
            for n in ("new encoder is at least 5% smaller than the old one", "every .br decodes with brotli -d to the original bytes",
                      "new encoder is within 2% of brotli -q 11"):
                record(AREA, n, NEED, "see description", True, "SKIPPED: no inputs in %s (run bench/perf-scripts/brotli-compare.sh)" % DIR)
            return
        old = new = ref = 0
        bad = []
        for r in raws:
            b = r[:-4]
            raw = open(r, "rb").read()
            old += os.path.getsize(b + ".old.br")
            new += os.path.getsize(b + ".new.br")
            for v in ("old", "new"):
                d = subprocess.run(["brotli", "-d", "-c", f"{b}.{v}.br"], capture_output=True).stdout
                if d != raw:
                    bad.append(os.path.basename(b) + "." + v)
            ref += len(subprocess.run(["brotli", "-q", "11", "-c", r], capture_output=True).stdout)
        pct = 100.0 * (new - old) / old
        record(AREA, "new encoder is at least 5% smaller than the old one", NEED, "new <= 0.95 * old", new <= 0.95 * old,
               "%d files: old %d B, new %d B (%.1f%%)" % (len(raws), old, new, pct))
        record(AREA, "every .br decodes with brotli -d to the original bytes", NEED, "0 mismatches", not bad,
               "mismatches: %s" % (bad[:5] or "none"))
        record(AREA, "new encoder is within 2% of brotli -q 11", NEED, "new <= 1.02 * reference", new <= 1.02 * ref,
               "new %d B, brotli -q 11 %d B (%+.2f%%)" % (new, ref, 100.0 * (new - ref) / ref))


def suites():
    return [_Run()]
