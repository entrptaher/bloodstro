#!/usr/bin/env bash
# perf.sh with every `blood` call logged (user+sys CPU, wall, max RSS, arguments) to ~/.cache/bs-build/bwrap/calls.log
# through agent/bwrap/blood, e.g. to split a cold build's CPU into site compile and island builds.
# usage: perf-wrap.sh [perf.sh args]   (same env as perf.sh)
set -eu
S=/home/ubuntu/dev/bloodstro/cli/scripts
G=$S/.perf-wrap.gen.sh
mkdir -p "$HOME/.cache/bs-build/bwrap"
sed 's#^export PATH=\$HOME/.blood/bin:\$PATH#export PATH=/home/ubuntu/dev/bloodstro/cli/scripts/agent/bwrap:$HOME/.blood/bin:$PATH#' "$S/perf.sh" > "$G"
grep -q "agent/bwrap" "$G" || { echo "perf.sh PATH line changed; update perf-wrap.sh"; rm -f "$G"; exit 2; }
trap 'rm -f "$G"' EXIT
bash "$G" "$@"
