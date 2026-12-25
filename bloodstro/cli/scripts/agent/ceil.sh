#!/usr/bin/env bash
# Ceiling of an incremental-staging win on the seeded generated workspace:
# seeded cold compile vs warm same vs body-only edit vs new plain fn in an existing file vs new plain-fn file.
# BLOOD=<compiler binary> (default `blood` on PATH). Run under bsrun.
# Env:
#   GEN      generated workspace dir containing site.main  (default ~/.cache/bs-build/perf/site/.bloodstro/gen)
#   C        scratch dir for this run                        (default ~/.cache/bs-build/ceil[bin suffix])
#   SEEDPATH seed DB dir copied to C/db                      (default ~/.cache/bloodstro/seed/site-extras)
#   EDITF    relative path of a page source under GEN         (default auto: first site/c/*.blood holding TARGET)
#   TARGET   literal replaced once for the body-only edit     (default auto: first string literal on a long line)
set -u
export PATH=$HOME/.blood/bin:$PATH
P=${P:-$HOME/.cache/bs-build/perf}
GEN=${GEN:-$P/site/.bloodstro/gen}
SEEDPATH=${SEEDPATH:-$HOME/.cache/bloodstro/seed/site-extras}
BIN=${BLOOD:-blood}
C=${C:-$HOME/.cache/bs-build/ceil$(basename "$BIN" | tr -c 'A-Za-z0-9_' _)}

[ -d "$GEN" ] || { echo "GEN missing: $GEN (run a cold bloodstro build of the demo first)" >&2; exit 2; }
rm -rf "$C"; mkdir -p "$C"
cp -r "$GEN" "$C/gen"
cd "$C/gen"

if [ -z "${EDITF:-}" ]; then
  for cand in site/c/pages__styles__plain.blood site/c/pages__about.blood $(ls site/c/*.blood | head -5); do
    if grep -q '"' "$cand" 2>/dev/null; then EDITF=$cand; break; fi
  done
fi
if [ -z "${TARGET:-}" ]; then
  TARGET=$(python3 - "$EDITF" <<'PY'
import re, sys
for line in open(sys.argv[1]):
    for m in re.findall(r'"([^"]{10,60})"', line):
        print(m)
        raise SystemExit
PY
)
fi
[ -n "$TARGET" ] || { echo "no TARGET literal found in $EDITF" >&2; exit 2; }
export TARGET

prof() {
  local lbl=$1 rc
  /usr/bin/time -f "$lbl wall %e user %U sys %S maxrss_kb %M" -o "$C/$1.time" \
    "$BIN" --db "$C/db" --self-profile-json build site.main -o "$C/out-$lbl" ${BUILD_FLAGS:-} > "$C/$1.json" 2> "$C/$1.log"
  rc=$?
  cat "$C/$1.time"
  python3 - "$C" "$lbl" "$rc" <<'PY'
import sys, os, json, re
c, lbl, rc = sys.argv[1], sys.argv[2], sys.argv[3]
out = open(os.path.join(c, lbl + ".json")).read()
fb = re.findall(r'"fallback"\s*:\s*"([a-z_]+)"', out)
print("  rc=%s fallbacks=%s" % (rc, sorted(set(fb)) or ["none-report"]))
log = open(os.path.join(c, lbl + ".log")).read()
i = log.find('{"profile"')
if i >= 0:
    d = json.JSONDecoder().raw_decode(log[i:])[0]
    for st in d.get("stages", []):
        if st.get("total_ns", 0) > 5_000_000:
            print("  stage %-22s %8.0f ms rss %+6d MB peak %s MB" % (
                st.get("stage", ""), st.get("total_ns", 0) / 1e6,
                st.get("rss_delta_bytes", 0) >> 20, (st.get("rss_peak_bytes") or 0) >> 20))
    q = d.get("query", {})
    if q.get("fallback"):
        print("  query.fallback %s" % q["fallback"])
    for k in ("fallback", "admit_path"):
        if k in d:
            print("  %s %s" % (k, str(d[k])[:200]))
PY
}

cp -r "$SEEDPATH" "$C/db"
prof cold
prof same

f=$EDITF
echo "edit $f (target: $TARGET)"
python3 - "$f" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
t = __import__("os").environ["TARGET"]
assert s.count(t) >= 1
open(p, "w").write(s.replace(t, t + "!", 1))
PY
prof body

printf '\npub fn bs_probe_x() -> u64 { 3 }\n' >> "$f"
prof newfn

printf 'namespace ceilprobe\n\npub fn bs_probe_y() -> u64 { 4 }\n' > site/c/bs_ceil_probe_file.blood
prof newfile
