#!/bin/bash
~/.cache/bs-perf/ws2/brtool.bin ~/.cache/bs-perf/site/.ssr/dist/client ~/.cache/bs-perf/brout 2>&1 | tail -${TAIL:-70}
