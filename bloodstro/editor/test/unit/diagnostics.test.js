'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { parseCheckOutput, parseLine, runCheck } = require('../../src/diagnostics');

const ROOT = '/proj';

test('parses file:line:col: error: message into 0-based LSP diagnostics', () => {
  const m = parseCheckOutput('src/pages/bad.bstro:5:6: error: unclosed `{` (expression never ends)\n1 error(s)\n', ROOT);
  assert.deepEqual([...m.keys()], ['/proj/src/pages/bad.bstro']);
  const [d] = m.get('/proj/src/pages/bad.bstro');
  assert.deepEqual(d.range.start, { line: 4, character: 5 });
  assert.equal(d.severity, 1);
  assert.equal(d.source, 'bloodstro');
  assert.equal(d.message, 'unclosed `{` (expression never ends)');
});

test('warnings, absolute paths, multiple files and dedupe', () => {
  const out = [
    '/abs/a.bstro:1:1: warning: unused import',
    'src/b.bstro:2:3: error: one',
    'src/b.bstro:2:3: error: one',
    'src/b.bstro:9:1: error: two',
    '2 error(s)',
  ].join('\n');
  const m = parseCheckOutput(out, ROOT);
  assert.equal(m.get('/abs/a.bstro')[0].severity, 2);
  assert.equal(m.get('/proj/src/b.bstro').length, 2);
});

test('blood-check lines remapped to .bstro sources', () => {
  const m = parseCheckOutput('[check] rejected type_mismatch: expected `str`, found `i64` (in src/pages/x.bstro:12:1)', ROOT);
  const [d] = m.get('/proj/src/pages/x.bstro');
  assert.equal(d.range.start.line, 11);
  assert.equal(d.severity, 1);
  assert.match(d.message, /type_mismatch/);
  const w = parseLine('warning: lint src/y.bstro:3: something');
  assert.equal(w.severity, 2);
  assert.equal(w.col, 1);
});

test('ignores noise lines and non-source files', () => {
  const m = parseCheckOutput('check passed: 12 routes, 33 ms\nisland Counter failed to build:\nerror: 1 definition(s) refused\nfoo.rs:3:4: error: x\n', ROOT);
  assert.equal(m.size, 0);
});

test('range widens to the token at the column when source is available', () => {
  const src = '<Card tittle="x" />\n';
  const m = parseCheckOutput('p.bstro:1:7: error: unknown prop', ROOT, () => src);
  const [d] = m.get('/proj/p.bstro');
  assert.deepEqual(d.range, { start: { line: 0, character: 6 }, end: { line: 0, character: 12 } });
});

test('runCheck captures stderr and exit code from a fake binary', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bsed-'));
  const bin = path.join(dir, 'fake');
  fs.writeFileSync(bin, '#!/bin/sh\necho "src/p.bstro:2:4: error: boom" >&2\nexit 1\n', { mode: 0o755 });
  const r = await runCheck(dir, bin);
  assert.equal(r.code, 1);
  const m = parseCheckOutput(r.output, dir);
  assert.equal(m.get(path.join(dir, 'src/p.bstro'))[0].message, 'boom');
});

test('end to end against the real bloodstro binary (skipped when absent)', async (t) => {
  const bin = path.resolve(__dirname, '../../../cli/out/bloodstro');
  const fixture = path.resolve(__dirname, '../../../cli/fixtures/site');
  if (!fs.existsSync(bin) || !fs.existsSync(fixture)) return t.skip('bloodstro binary not built');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bsed-real-'));
  fs.cpSync(fixture, dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'src/pages/bad.bstro'), '---\nlet x = 1\n---\n<div>\n  <p>{x</p>\n');
  const r = await runCheck(dir, bin);
  assert.equal(r.code, 1);
  const m = parseCheckOutput(r.output, dir);
  const ds = m.get(path.join(dir, 'src/pages/bad.bstro'));
  assert.ok(ds, r.output);
  assert.equal(ds[0].range.start.line, 4);
  assert.match(ds[0].message, /unclosed/);
  fs.rmSync(dir, { recursive: true, force: true });
});
