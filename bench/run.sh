#!/usr/bin/env bash
# Thin wrapper so the harness is invoked uniformly. All flags: see README.md or `./run.sh --help`.
set -euo pipefail
exec python3 "$(cd "$(dirname "$0")" && pwd)/run.py" "$@"
