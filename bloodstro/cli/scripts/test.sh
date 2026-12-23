#!/usr/bin/env bash
# Unit tests for rt, islands, content, cli in a private workspace copy (extras excluded), then the e2e suite.
set -eu
export PATH=$HOME/.blood/bin:$PATH
FW=$(cd "$(dirname "$0")/../.." && pwd)
WS=${BS_WS:-/tmp/bs-core-ws}
bash "$FW/cli/scripts/build.sh" >/dev/null
(cd "$WS" && blood test)
bash "$FW/cli/fixtures/e2e.sh" | tail -3
