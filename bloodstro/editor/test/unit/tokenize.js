'use strict';
// Tokenizes text with the shipped grammars (same engine as VS Code).
const fs = require('fs');
const path = require('path');
const vsctm = require('vscode-textmate');
const onig = require('vscode-oniguruma');
const root = path.join(__dirname, '..', '..');
const files = {
  'text.html.bloodstro': path.join(root, 'syntaxes/bloodstro.tmLanguage.json'),
  'source.blood': path.join(root, 'syntaxes/blood.tmLanguage.json'),
  'source.css': path.join(root, 'node_modules/tm-grammars/grammars/css.json'),
  'source.js': path.join(root, 'node_modules/tm-grammars/grammars/javascript.json'),
};
const wasm = fs.readFileSync(require.resolve('vscode-oniguruma/release/onig.wasm')).buffer;
const lib = onig.loadWASM(wasm).then(() => ({
  createOnigScanner: (p) => new onig.OnigScanner(p),
  createOnigString: (s) => new onig.OnigString(s),
}));
const registry = new vsctm.Registry({
  onigLib: lib,
  loadGrammar: async (scope) => {
    const f = files[scope];
    return f ? vsctm.parseRawGrammar(fs.readFileSync(f, 'utf8'), f) : null;
  },
});
let grammar;
async function tokenize(text) {
  grammar = grammar || (await registry.loadGrammar('text.html.bloodstro'));
  let st = vsctm.INITIAL;
  const out = [];
  text.split('\n').forEach((line, n) => {
    const r = grammar.tokenizeLine(line, st);
    for (const t of r.tokens) out.push({ line: n, text: line.slice(t.startIndex, t.endIndex), scopes: t.scopes });
    st = r.ruleStack;
  });
  return out;
}
// scopes of the first token whose text equals `text` (and optionally contains scope `within`)
async function scopesOf(src, text, nth = 0) {
  const toks = (await tokenize(src)).filter((t) => t.text === text);
  if (!toks[nth]) throw new Error(`no token ${JSON.stringify(text)} #${nth} in tokens: ` + JSON.stringify((await tokenize(src)).map((t) => t.text)));
  return toks[nth].scopes;
}
module.exports = { tokenize, scopesOf };
