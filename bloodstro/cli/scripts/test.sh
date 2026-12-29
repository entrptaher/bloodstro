#!/usr/bin/env bash
# Unit tests for rt, islands, content, cli in a private workspace copy (extras excluded), then the e2e suite.
set -euo pipefail  # an e2e failure must fail this script even through `| tail`
# The toolchain package.lock pins wins; ~/.blood/bin is the fallback, so another default Blood
# version cannot shadow it.
PINNED=$HOME/.blood/toolchains/v0.0.19
if [ -x "$PINNED/blood" ]; then
  export PATH=$PINNED:$PATH
else
  export PATH=$HOME/.blood/bin:$PATH
fi
FW=$(cd "$(dirname "$0")/../.." && pwd)
WS=${BS_WS:-$HOME/.cache/bs-build/core-ws}  # not /tmp: it is RAM (tmpfs) shared by every build
bash "$FW/cli/scripts/build.sh" >/dev/null
(cd "$WS" && blood test)
bash "$FW/cli/fixtures/e2e.sh" | tail -3
