'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const root = path.resolve(__dirname, '../..');
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));

test('manifest references only files that exist and parse as JSON', () => {
  const c = pkg.contributes;
  const files = [...c.languages.map((l) => l.configuration), ...c.grammars.map((g) => g.path), ...c.snippets.map((s) => s.path)];
  for (const f of files) JSON.parse(fs.readFileSync(path.join(root, f), 'utf8'));
  assert.ok(pkg.main ? fs.existsSync(path.join(root, pkg.main)) : true);
});

test('snippets have prefix and body, prefixes unique', () => {
  const sn = JSON.parse(fs.readFileSync(path.join(root, 'snippets/bloodstro.code-snippets.json'), 'utf8'));
  const prefixes = Object.values(sn).map((s) => { assert.ok(s.body && s.prefix); return s.prefix; });
  assert.equal(new Set(prefixes).size, prefixes.length);
  assert.ok(prefixes.length >= 10);
});

test('language configuration compiles its regexes', () => {
  const lc = JSON.parse(fs.readFileSync(path.join(root, 'language-configuration.json'), 'utf8'));
  new RegExp(lc.wordPattern);
  for (const r of lc.onEnterRules) { new RegExp(r.beforeText); new RegExp(r.afterText); }
  const r = lc.onEnterRules[0];
  assert.ok(new RegExp(r.beforeText).test('<div class="a">'));
  assert.ok(!new RegExp(r.beforeText).test('<br>'));
  assert.ok(new RegExp(r.afterText).test('</div>'));
});

test('.vscodeignore keeps tests out of the package', () => {
  const ig = fs.readFileSync(path.join(root, '.vscodeignore'), 'utf8');
  for (const x of ['test/**', '*.vsix']) assert.ok(ig.includes(x), x);
});

test('packaged vsix (when built) bundles the client dependency and server files', () => {
  const { execFileSync } = require('child_process');
  const v = fs.readdirSync(root).find((f) => f.endsWith('.vsix'));
  if (!v) return;
  const list = execFileSync('unzip', ['-Z1', path.join(root, v)]).toString();
  for (const f of ['extension/src/server.js', 'extension/src/client.js', 'extension/syntaxes/bloodstro.tmLanguage.json', 'extension/node_modules/vscode-languageclient/package.json']) assert.ok(list.includes(f), f);
  assert.ok(!/extension\/test\//.test(list));
});
