#!/usr/bin/env bash
# tools/top.sh WORKSPACE_DIR ID [N]: top-N functions by code size of island ID (builds with --symbols, wasm-opt -g -Oz).
export PATH="$HOME/.blood/bin:$PATH"
cd "$1" && blood build "$2/wasm" --target wasm32-unknown-unknown --emit cdylib --opt z --symbols -o /tmp/top.wasm >/dev/null && \
wasm-opt -g -Oz --all-features /tmp/top.wasm -o /tmp/top.o.wasm && \
wasm-objdump -x /tmp/top.o.wasm | sed -n '/^Code/,/^Data/p' | sed -n 's/^ - func\[[0-9]*\] size=\([0-9]*\) <\(.*\)>/\1 \2/p' | sed 's/\$[0-9a-f]\{16,\}//g' | sort -rn | head -${3:-25}
