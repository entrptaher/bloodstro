'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');
const { pathToFileURL } = require('url');

const SERVER = path.resolve(__dirname, '../../src/server.js');
const DEMO = path.resolve(__dirname, '../../../../bloodstro-demo');

const live = new Set();
process.on('exit', () => live.forEach((p) => p.kill()));
test.after(() => live.forEach((p) => p.kill()));
class Client {
  constructor(env = {}) {
    this.p = spawn(process.execPath, [SERVER], { env: { ...process.env, ...env }, stdio: ['pipe', 'pipe', 'inherit'] });
    live.add(this.p); this.p.on('exit', () => live.delete(this.p));
    this.buf = Buffer.alloc(0); this.id = 0; this.pending = new Map(); this.notes = []; this.waiters = [];
    this.p.stdout.on('data', (c) => {
      this.buf = Buffer.concat([this.buf, c]);
      for (;;) {
        const he = this.buf.indexOf('\r\n\r\n'); if (he < 0) return;
        const len = +/Content-Length: *(\d+)/i.exec(this.buf.slice(0, he).toString())[1];
        if (this.buf.length < he + 4 + len) return;
        const msg = JSON.parse(this.buf.slice(he + 4, he + 4 + len).toString('utf8'));
        this.buf = this.buf.slice(he + 4 + len);
        if (msg.id !== undefined && this.pending.has(msg.id)) { this.pending.get(msg.id)(msg); this.pending.delete(msg.id); }
        else { this.notes.push(msg); this.waiters = this.waiters.filter((w) => !w(msg)); }
      }
    });
  }
  send(o) { const s = JSON.stringify({ jsonrpc: '2.0', ...o }); this.p.stdin.write(`Content-Length: ${Buffer.byteLength(s)}\r\n\r\n${s}`); }
  request(method, params) { const id = ++this.id; return new Promise((res) => { this.pending.set(id, res); this.send({ id, method, params }); }); }
  notify(method, params) { this.send({ method, params }); }
  waitFor(pred, ms = 20000) {
    const hit = this.notes.find(pred); if (hit) return Promise.resolve(hit);
    return new Promise((res, rej) => { const t = setTimeout(() => rej(new Error('timeout waiting for notification')), ms); this.waiters.push((m) => { if (pred(m)) { clearTimeout(t); res(m); return true; } return false; }); });
  }
  async init(root) { const r = await this.request('initialize', { processId: null, rootUri: pathToFileURL(root).href, capabilities: {} }); this.notify('initialized', {}); return r; }
  open(file, text) { this.notify('textDocument/didOpen', { textDocument: { uri: pathToFileURL(file).href, languageId: 'bloodstro', version: 1, text } }); return pathToFileURL(file).href; }
  async close() { await this.request('shutdown', null); this.notify('exit'); await new Promise((r) => this.p.on('exit', r)); }
}
const diagFor = (uri, pred = () => true) => (m) => m.method === 'textDocument/publishDiagnostics' && m.params.uri === uri && pred(m.params);
function tmpProject() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bslsp-'));
  fs.cpSync(path.join(DEMO, 'src'), path.join(dir, 'src'), { recursive: true });
  return dir;
}

test('initialize advertises the implemented capabilities and shuts down cleanly', async () => {
  const c = new Client();
  const r = await c.init(DEMO);
  const cap = r.result.capabilities;
  assert.ok(cap.documentSymbolProvider);
  assert.ok(cap.completionProvider.triggerCharacters.includes('<'));
  assert.equal(cap.textDocumentSync.change, 1);
  await c.close();
});

test('unknown request gets a MethodNotFound error', async () => {
  const c = new Client();
  await c.init(DEMO);
  const r = await c.request('textDocument/nope', {});
  assert.equal(r.error.code, -32601);
  await c.close();
});

test('document symbols for a real component', async () => {
  const c = new Client();
  await c.init(DEMO);
  const f = path.join(DEMO, 'src/components/PostCard.bstro');
  const uri = c.open(f, fs.readFileSync(f, 'utf8'));
  const r = await c.request('textDocument/documentSymbol', { textDocument: { uri } });
  const fmSym = r.result.find((s) => s.name === 'frontmatter');
  assert.ok(fmSym);
  const names = fmSym.children.map((s) => s.name);
  assert.ok(names.includes('TagList'), names.join());
  const props = fmSym.children.find((s) => s.name === 'Props');
  assert.deepEqual(props.children.map((s) => s.name), ['id', 'title', 'description', 'pub_date', 'tags', 'minutes']);
  assert.ok(r.result.some((s) => s.name === 'TagList' && s.kind === 5));
  assert.ok(r.result.some((s) => s.name === 'style' && s.range.start.line > 5));
  await c.close();
});

test('component name completion lists src/components and adds the missing import', async () => {
  const c = new Client();
  await c.init(DEMO);
  const f = path.join(DEMO, 'src/pages/zz.bstro');
  const text = '---\nlet a = 1\n---\n<div>\n  <Cal\n</div>\n';
  const uri = c.open(f, text);
  const r = await c.request('textDocument/completion', { textDocument: { uri }, position: { line: 4, character: 6 } });
  const labels = r.result.items.map((i) => i.label);
  assert.ok(labels.includes('Callout'), labels.join());
  assert.ok(!labels.includes('Footer'), 'prefix filtered');
  const it = r.result.items.find((i) => i.label === 'Callout');
  assert.equal(it.additionalTextEdits[0].newText, 'import Callout from "../components/Callout.bstro"\n');
  assert.deepEqual(it.additionalTextEdits[0].range.start, { line: 2, character: 0 });
  assert.deepEqual(it.textEdit.range, { start: { line: 4, character: 3 }, end: { line: 4, character: 6 } });
  await c.close();
});

test('islands are offered with all components when `<` is typed', async () => {
  const c = new Client();
  await c.init(DEMO);
  const f = path.join(DEMO, 'src/pages/zz.bstro');
  const uri = c.open(f, '<');
  const r = await c.request('textDocument/completion', { textDocument: { uri }, position: { line: 0, character: 1 } });
  const labels = r.result.items.map((i) => i.label);
  for (const n of ['Article', 'Callout', 'Footer', 'Header', 'PostCard', 'TagList', 'Counter', 'Search', 'ThemeToggle', 'Base', 'Post', 'Fragment', 'slot']) assert.ok(labels.includes(n), `${n} in ${labels}`);
  assert.match(r.result.items.find((i) => i.label === 'Counter').detail, /^island /);
  await c.close();
});

test('prop completion resolves the imported component, marks required, skips used props', async () => {
  const c = new Client();
  await c.init(DEMO);
  const f = path.join(DEMO, 'src/pages/zz.bstro');
  const text = '---\nimport Callout from "../components/Callout.bstro"\nimport PostCard from "../components/PostCard.bstro"\n---\n<Callout type="info" ti />\n<PostCard id="a"  />\n';
  const uri = c.open(f, text);
  let r = await c.request('textDocument/completion', { textDocument: { uri }, position: { line: 4, character: 23 } });
  let labels = r.result.items.map((i) => i.label);
  assert.ok(labels.includes('title'));
  assert.ok(!labels.includes('type'), 'already used');
  assert.ok(labels.includes('client:visible'));
  assert.ok(labels.includes('set:html'));
  r = await c.request('textDocument/completion', { textDocument: { uri }, position: { line: 5, character: 18 } });
  const byLabel = Object.fromEntries(r.result.items.map((i) => [i.label, i]));
  assert.ok(byLabel.title && byLabel.minutes && byLabel.tags);
  assert.ok(!byLabel.id);
  assert.equal(byLabel.minutes.detail, 'u64');
  assert.equal(byLabel.minutes.documentation, 'required');
  await c.close();
});

test('optional props (with defaults) and directives context', async () => {
  const c = new Client();
  await c.init(DEMO);
  const f = path.join(DEMO, 'src/pages/zz.bstro');
  const text = '---\nimport Counter from "../islands/Counter.bstro"\n---\n<Counter  />\n<style ></style>\n<script ></script>\n<p  ></p>\n';
  const uri = c.open(f, text);
  const at = (line, character) => c.request('textDocument/completion', { textDocument: { uri }, position: { line, character } }).then((r) => r.result.items);
  const cnt = await at(3, 9);
  const start = cnt.find((i) => i.label === 'start');
  assert.equal(start.detail, 'i64 = 0');
  assert.equal(start.documentation, 'optional');
  const st = (await at(4, 7)).map((i) => i.label);
  assert.ok(st.includes('is:global') && st.includes('define:vars') && !st.includes('client:load') && !st.includes('is:inline'));
  const sc = (await at(5, 8)).map((i) => i.label);
  assert.ok(sc.includes('is:inline') && !sc.includes('is:global'));
  const p = (await at(6, 3)).map((i) => i.label);
  assert.ok(p.includes('set:html') && p.includes('class:list') && !p.includes('client:idle'));
  await c.close();
});

test('no completion inside frontmatter, expressions, quoted values or closing tags', async () => {
  const c = new Client();
  await c.init(DEMO);
  const f = path.join(DEMO, 'src/pages/zz.bstro');
  const text = '---\nlet a = 1 < 2\n---\n<p>{x}</p>\n<Callout title="a <b" />\n</p>\n<Callout title={a  } />';
  const uri = c.open(f, text);
  const at = (line, character) => c.request('textDocument/completion', { textDocument: { uri }, position: { line, character } }).then((r) => r.result);
  assert.equal(await at(1, 13), null);
  assert.equal(await at(3, 6), null);
  assert.equal(await at(4, 18), null);
  assert.equal(await at(5, 2), null);
  assert.equal(await at(6, 18), null);
  await c.close();
});

test('diagnostics: unterminated frontmatter is reported immediately without the CLI', async () => {
  const c = new Client({ BLOODSTRO_BIN: '/nonexistent/bloodstro' });
  await c.init(DEMO);
  const f = path.join(DEMO, 'src/pages/zz.bstro');
  const uri = c.open(f, '---\nlet a = 1\n<p/>');
  const m = await c.waitFor(diagFor(uri, (p) => p.diagnostics.length > 0));
  assert.match(m.params.diagnostics[0].message, /unterminated frontmatter/);
  assert.equal(m.params.diagnostics[0].severity, 1);
  await c.close();
});

test('diagnostics: `bloodstro check` output becomes publishDiagnostics, cleared on the next clean run', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bsfake-'));
  fs.mkdirSync(path.join(dir, 'src/pages'), { recursive: true });
  const bin = path.join(dir, 'fakebin');
  const state = path.join(dir, 'state');
  fs.writeFileSync(bin, `#!/bin/sh\nif [ -f "${state}" ]; then echo "check passed: 1 routes, 1 ms" >&2; exit 0; fi\necho "src/pages/a.bstro:2:4: error: boom" >&2\necho "src/pages/b.bstro:1:1: warning: careful" >&2\necho "2 error(s)" >&2\nexit 1\n`, { mode: 0o755 });
  const c = new Client({ BLOODSTRO_BIN: bin });
  await c.init(dir);
  const fa = path.join(dir, 'src/pages/a.bstro');
  const ua = c.open(fa, '<p>\n<b >x</b>\n</p>\n');
  const m = await c.waitFor(diagFor(ua, (p) => p.diagnostics.length === 1));
  const d = m.params.diagnostics[0];
  assert.equal(d.message, 'boom');
  assert.deepEqual(d.range.start, { line: 1, character: 3 });
  const ub = pathToFileURL(path.join(dir, 'src/pages/b.bstro')).href;
  const mb = await c.waitFor(diagFor(ub, (p) => p.diagnostics.length === 1));
  assert.equal(mb.params.diagnostics[0].severity, 2);
  fs.writeFileSync(state, '');
  c.notes.length = 0;
  c.notify('textDocument/didSave', { textDocument: { uri: ua } });
  await c.waitFor(diagFor(ua, (p) => p.diagnostics.length === 0));
  await c.waitFor(diagFor(ub, (p) => p.diagnostics.length === 0));
  await c.close();
});

test('diagnostics against the real bloodstro binary', async (t) => {
  const bin = path.resolve(__dirname, '../../../cli/out/bloodstro');
  const fixture = path.resolve(__dirname, '../../../cli/fixtures/site');
  if (!fs.existsSync(bin) || !fs.existsSync(fixture)) return t.skip('bloodstro binary not built');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bsreal-'));
  fs.cpSync(fixture, dir, { recursive: true });
  const f = path.join(dir, 'src/pages/bad.bstro');
  const text = '---\nlet x = 1\n---\n<div>\n  <p>{x</p>\n';
  fs.writeFileSync(f, text);
  const c = new Client({ BLOODSTRO_BIN: bin });
  await c.init(dir);
  const uri = c.open(f, text);
  const m = await c.waitFor(diagFor(uri, (p) => p.diagnostics.length > 0), 60000);
  assert.equal(m.params.diagnostics[0].range.start.line, 4);
  assert.match(m.params.diagnostics[0].message, /unclosed/);
  await c.close();
  fs.rmSync(dir, { recursive: true, force: true });
});
