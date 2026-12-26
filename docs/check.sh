#!/usr/bin/env bash
# Extracts and executes every snippet in docs/**/*.md and bloodstro/README.md. Exit non-zero on any failure.
# Usage: docs/check.sh [label-substring]
exec python3 "$(dirname "$0")/check.py" "$@"
