#!/usr/bin/env bash
# Runs every editor test: grammar assertions, grammar snapshots, diagnostics adapter, LSP, packaging check.
set -euo pipefail
cd "$(dirname "$0")"
[ -d node_modules ] || npm install --no-audit --no-fund >/dev/null
G="-g syntaxes/bloodstro.tmLanguage.json -g syntaxes/blood.tmLanguage.json -g node_modules/tm-grammars/grammars/css.json -g node_modules/tm-grammars/grammars/javascript.json"
echo "== grammar assertions"
npx vscode-tmgrammar-test $G 'test/assert/*.bstro'
echo "== grammar snapshots"
npx vscode-tmgrammar-snap -s text.html.bloodstro $G 'test/snap/*.bstro'
echo "== unit tests (diagnostics adapter, LSP, extension manifest)"
node --test test/unit/
