#!/usr/bin/env bash
# Builds the Blood compiler (dev build) from a private copy of _ref/blood (MIT; LICENSE and
# THIRD-PARTY-NOTICES.md kept) with its own database and private cache, into a private binary path,
# then builds a matching sealed std-store with that new binary (K2 seal binds the compiler image:
# tools/build-linux-compiler-release.sh:913-917; BUILD_PERF.md "What incremental staging would win").
# Never writes to _ref/blood, ~/.blood or ~/.cache/blood (pkgs are read-only copied).
#
# LEAD IDLE-WINDOW ONLY: refuses to run without BS_IDLE_WINDOW=1 (a compiler build peaked at 2.7-6 GB
# RSS plus swap on the shared machine). Always runs under bsrun (re-execs via bsrun if not held).
# The two steps (compiler, then std-store) run one after another under one watchdog each that (every 3 s)
# TERM then KILL only that step's own setsid process group (-$B, never pkill/pgrep) when
# MemAvailable < ${MIN_AVAIL_MB:-1500}, swap in use grows by > ${SWAP_CAP_MB:-1500} MB, or
# database + cache pass ${DISK_CAP_MB:-8000} MB.
#
# Env:
#   SRC   private source dir            (default ~/.cache/bs-build/blood-src-staging)
#   OUT   output compiler binary        (default ~/.cache/bs-build/blood-dev)
#   STDO  output sealed std-store dir   (default ~/.cache/bs-build/blood-dev-std-store)
#   DB    private blood db              (default ~/.cache/bs-build/blood-src-db)
#   STD_DB private std-store blood db   (default ~/.cache/bs-build/blood-std-db)
#   BLOOD_REPO read-only git repo       (default /data/workspace/dev/_ref/blood)
#   BLOOD_REV  git rev to archive       (default v0.0.19; peels to 2d107f13)
#   PATCH  optional python patch script applied to SRC after extract (e.g. patches/blood-staging-v0.0.19.py)
# usage: BS_IDLE_WINDOW=1 PATCH=$PWD/bloodstro/cli/scripts/patches/blood-staging-v0.0.19.py bash bloodstro/cli/scripts/agent/blood-build.sh [fresh]
set -u
if [ "${BS_IDLE_WINDOW:-0}" != 1 ]; then
  echo "refusing compiler build: set BS_IDLE_WINDOW=1 only in the lead's idle-machine window" >&2
  exit 2
fi
if [ -z "${BSRUN_HELD:-}" ]; then
  export BS_TIMEOUT=${BS_TIMEOUT:-7200} BS_IDLE_WINDOW=1
  exec /data/workspace/dev/_work/bin/bsrun bash "$0" "$@"
fi
set -e

S=${SRC:-$HOME/.cache/bs-build/blood-src-staging}
L=${LOG:-$HOME/.cache/bs-build/blood-build.log}
DB=${DB:-$HOME/.cache/bs-build/blood-src-db}
STD_DB=${STD_DB:-$HOME/.cache/bs-build/blood-std-db}
X=${XDG_BUILD:-$HOME/.cache/bs-build/blood-src-xdg}
OUT=${OUT:-$HOME/.cache/bs-build/blood-dev}
STDO=${STD_STORE_OUT:-$HOME/.cache/bs-build/blood-dev-std-store}
BLOOD_REPO=${BLOOD_REPO:-/data/workspace/dev/_ref/blood}
BLOOD_REV=${BLOOD_REV:-v0.0.19}
PATCH=${PATCH:-}

export PATH=$HOME/.blood/bin:$PATH

if [ "${1:-}" = fresh ] || [ ! -f "$S/workspace.blood" ]; then
  case "$S" in
    "$HOME"/.cache/bs-build/*) ;;
    *) echo "SRC must be under $HOME/.cache/bs-build (got $S)" >&2; exit 2 ;;
  esac
  rm -rf "$S"
  mkdir -p "$S"
  git -C "$BLOOD_REPO" archive "$BLOOD_REV" | tar -x -C "$S"
fi
if [ -n "$PATCH" ]; then
  python3 "$PATCH" "$S"
fi

case "$STDO" in
  "$HOME"/.cache/bs-build/*) ;;
  *) echo "STDO must be under $HOME/.cache/bs-build (got $STDO)" >&2; exit 2 ;;
esac
rm -rf "$STDO"
mkdir -p "$STDO" "$X/blood"
if [ ! -d "$X/blood/pkgs" ]; then
  rsync -a --exclude '.*blood-tmp-*' "$HOME/.cache/blood/pkgs" "$X/blood/"
fi

cd "$S"
: > "$L"

run_guarded() { # $1 = step label, remaining = command (env assignments included as `env K=V ...`)
  local lbl=$1 rc=0 n=0 a d sw rss swap0
  shift
  echo "STEP $lbl START $(date -Is) load=$(cut -d' ' -f1-3 /proc/loadavg) cmd: $*" | tee -a "$L"
  setsid /usr/bin/time -f "BUILD $lbl wall %e cpu %U+%S maxrss_kb %M" nice -n 15 "$@" >> "$L" 2>&1 &
  B=$!
  swap0=$(awk '/SwapTotal/{t=$2} /SwapFree/{f=$2} END {print int((t-f)/1024)}' /proc/meminfo)
  while kill -0 "$B" 2>/dev/null; do
    a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
    d=$(du -sm "$DB" "$STD_DB" "$X" 2>/dev/null | awk '{s+=$1} END {print s+0}')
    sw=$(( $(awk '/SwapTotal/{t=$2} /SwapFree/{f=$2} END {print int((t-f)/1024)}' /proc/meminfo) - swap0 ))
    n=$((n+1))
    if [ $((n % 10)) = 0 ]; then
      rss=$(ps -o rss= --ppid "$B" 2>/dev/null | sort -n | tail -1 | tr -d ' ')
      echo "SAMPLE $lbl $(date +%H:%M:%S) mem_avail ${a}MB swap +${sw}MB db+cache ${d}MB child_rss ${rss:-0}KB" >> "$L"
    fi
    if [ "$a" -lt "${MIN_AVAIL_MB:-1500}" ] || [ "$d" -gt "${DISK_CAP_MB:-8000}" ] || [ "$sw" -gt "${SWAP_CAP_MB:-1500}" ]; then
      echo "WATCHDOG $lbl: mem_avail ${a} MB, swap +${sw} MB, db+cache ${d} MB: stopping process group $B" | tee -a "$L" >&2
      kill -TERM -- "-$B" 2>/dev/null || true
      sleep 2
      kill -KILL -- "-$B" 2>/dev/null || true
      rc=3
      break
    fi
    sleep 3
  done
  if [ "$rc" = 0 ]; then
    wait "$B" || rc=$?
  else
    wait "$B" 2>/dev/null || true
  fi
  echo "STEP $lbl EXIT $rc $(date -Is) load=$(cut -d' ' -f1-3 /proc/loadavg)" | tee -a "$L"
  return "$rc"
}

run_guarded compiler env XDG_CACHE_HOME="$X" blood --db "$DB" build --dev blood.drive.main -o "$OUT" || exit $?
"$OUT" --version | tee -a "$L"

run_guarded std-store env XDG_CACHE_HOME="$X" BLOOD_STD_STORE=0 BLOOD_OBJ_CACHE=0 BLOOD_CALLS=off \
  "$OUT" --db "$STD_DB" build --std-store "$STDO" || exit $?
[ -s "$STDO/sysroot.k2" ] || { echo "std-store build produced no sysroot.k2" | tee -a "$L" >&2; exit 1; }
chmod -R u+rwX,go+rX,go-w "$STDO"
echo "OK compiler=$OUT std-store=$STDO" | tee -a "$L"
