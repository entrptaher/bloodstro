# editor progress (all proved by `bash bloodstro/editor/test.sh`: 2 snapshot files, 39 node tests)
- [done] bloodstro.tmLanguage.json: frontmatter+Blood, HTML, {expr}, components/Fragment/slot, client:/set:/class:list/define:vars/is: directives, <style> CSS, <script> JS. Proof: test/unit/grammar.test.js (16), test/snap/*.snap (2 files)
- [done] extension: package.json, language-configuration.json, snippets (14), .vscodeignore. Proof: `npx @vscode/vsce package` -> bloodstro-0.1.0.vsix; test/unit/package.test.js
- [done] diagnostics adapter src/diagnostics.js (parses `file:line:col: error: msg` and remapped blood lines). Proof: test/unit/diagnostics.test.js (7, incl. real cli binary)
- [done] stdio LSP src/server.js (+src/bstro.js): diagnostics, documentSymbol, completion. Proof: test/unit/lsp.test.js (12, over stdio, incl. real binary)
- [skipped] formatter (not attempted: idempotence on all demo files not guaranteed)
- Gaps: not run inside a real VS Code (client.js untested); diagnostics only after open/save, whole-project check (~1s+); no hover/definition. No machine-readable `check` output was needed.
