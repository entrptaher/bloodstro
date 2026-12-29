#!/usr/bin/env bash
# Black-box conformance suite for Bloodstro. Exits non-zero on any failure.
#   bash conformance/run.sh            build the CLI privately, run every area
#   ONLY=routing,render bash ...       run selected areas (file names in areas/)
#   NOBUILD=1                          reuse conformance/out/bloodstro (copied into the run)
# Hermetic (details in lib.py): CONF_RUN_ID (default <pid>-<timestamp>) names
# ~/.cache/bs-conformance-runs/<id>, which holds the framework snapshot (CONF_FW=worktree|<git rev>), the CLI workspace (BS_WS),
# fixtures (CONF_TMP), the compile store (BLOODSTRO_STORE), locks, logs and TMPDIR; it is removed after a run without
# failures. CONF_PORT_OFFSET (default 0; 3000, 6000 or 9000 for a second, third, fourth run) shifts every port.
set -u
# The toolchain package.lock pins wins; ~/.blood/bin is the fallback, so another default Blood
# version cannot shadow it.
PINNED=$HOME/.blood/toolchains/v0.0.19
if [ -x "$PINNED/blood" ]; then
  export PATH=$PINNED:$PATH
else
  export PATH=$HOME/.blood/bin:$PATH
fi
HERE=$(cd "$(dirname "$0")" && pwd)
export CONF_RUN_ID=${CONF_RUN_ID:-$$-$(date +%Y%m%d-%H%M%S)}
EXPORTS=$(python3 "$HERE/lib.py" --exports) || exit 2
eval "$EXPORTS"
mkdir -p "$HERE/out" "$BS_WS" "$CONF_RUN_DIR/logs"
cp -f "$BLOODSTRO_HOME/package.lock" "$BS_WS/package.lock" 2>/dev/null
if [ -z "${NOBUILD:-}" ]; then
  LOG=$CONF_RUN_DIR/logs/cli-build.log
  for i in 1 2 3 4; do
    nice -n 10 bash "$BLOODSTRO_HOME/cli/scripts/build.sh" >"$LOG" 2>&1
    [ -x "$BS_WS/cli/out/bloodstro" ] && grep -q '^ok: built' "$LOG" && break
    grep -q superseded "$LOG" || break
    sleep 3
  done
  grep -q '^ok: built' "$LOG" || { cat "$LOG"; echo "CLI build failed (run dir $CONF_RUN_DIR kept)"; exit 2; }
  # build.sh wrote $BLOODSTRO_HOME/cli/out/bloodstro (inside the run when it is the snapshot). Declared outputs, only for a
  # working-tree run (a CONF_FW=<rev> binary is not the checkout's): cli/out/bloodstro and out/bloodstro, replaced atomically.
  if [ "${CONF_FW:-worktree}" = worktree ]; then
    for dst in "$HERE/../cli/out/bloodstro" "$HERE/out/bloodstro"; do
      mkdir -p "$(dirname "$dst")"
      cp -f "$BS_WS/cli/out/bloodstro" "$dst.$CONF_RUN_ID" && mv -f "$dst.$CONF_RUN_ID" "$dst"
    done
  fi
  export BLOODSTRO="$BLOODSTRO_HOME/cli/out/bloodstro"
else
  export BLOODSTRO="${BLOODSTRO:-$HERE/out/bloodstro}"
fi
python3 "$HERE/run.py"
