#!/usr/bin/env node
'use strict';
// Minimal Bloodstro language server over stdio (JSON-RPC 2.0, Content-Length framing). No dependencies.
// Features: diagnostics (`bloodstro check` on open/save + in-process frontmatter check), document symbols,
// completion of component names, component props and directives.
const fs = require('fs');
const path = require('path');
const { fileURLToPath, pathToFileURL } = require('url');
const { parseCheckOutput, runCheck } = require('./diagnostics');
const { splitFrontmatter, indexComponents, parseImports, tagAt, parseProps } = require('./bstro');

const DIRECTIVES = [
  ['client:load', 'Hydrate immediately on page load'],
  ['client:idle', 'Hydrate when the browser is idle'],
  ['client:visible', 'Hydrate when scrolled into view'],
  ['client:media', 'Hydrate when a media query matches: client:media="(max-width: 600px)"'],
  ['client:only', 'Skip SSR, render on the client only'],
  ['set:html', 'Set inner HTML from an expression (not escaped; trusted input only)'],
  ['set:text', 'Set inner text from an expression (escaped)'],
  ['class:list', 'Build class from strings, lists and {name: bool} maps'],
  ['define:vars', 'Expose frontmatter values as CSS custom properties (on <style>)'],
  ['is:global', 'Do not scope this <style>'],
  ['is:inline', 'Do not bundle this <script>'],
  ['is:raw', 'Treat contents as raw text'],
];
const CLIENT_VALUES = ['load', 'idle', 'visible', 'media', 'only'];

class Server {
  constructor(write) {
    this.write = write;
    this.docs = new Map(); // uri -> {text, version}
    this.rootPath = null;
    this.bin = process.env.BLOODSTRO_BIN || 'bloodstro';
    this.published = new Map(); // project root -> Set(uri)
    this.shutdownReq = false;
    this.running = new Map();
  }

  send(msg) { this.write(JSON.stringify({ jsonrpc: '2.0', ...msg })); }
  reply(id, result) { this.send({ id, result }); }
  fail(id, code, message) { this.send({ id, error: { code, message } }); }
  notify(method, params) { this.send({ method, params }); }

  projectRoot(file) {
    let d = path.dirname(file);
    for (;;) {
      if (fs.existsSync(path.join(d, 'bloodstro.config.blood')) || fs.existsSync(path.join(d, 'src', 'pages'))) return d;
      const up = path.dirname(d);
      if (up === d) break;
      d = up;
    }
    return this.rootPath || path.dirname(file);
  }

  async handle(msg) {
    const { id, method, params } = msg;
    try {
      switch (method) {
        case 'initialize': {
          if (params && params.rootUri) this.rootPath = fileURLToPath(params.rootUri);
          const io = (params && params.initializationOptions) || {};
          if (io.bloodstroPath) this.bin = io.bloodstroPath;
          return this.reply(id, {
            capabilities: {
              textDocumentSync: { openClose: true, change: 1, save: { includeText: false } },
              documentSymbolProvider: true,
              completionProvider: { triggerCharacters: ['<', ' ', ':', '.'], resolveProvider: false },
            },
            serverInfo: { name: 'bloodstro-ls', version: '0.1.0' },
          });
        }
        case 'initialized': return;
        case 'shutdown': this.shutdownReq = true; return this.reply(id, null);
        case 'exit': process.exit(this.shutdownReq ? 0 : 1); return;
        case 'textDocument/didOpen': {
          const d = params.textDocument;
          this.docs.set(d.uri, { text: d.text, version: d.version });
          this.quickDiagnostics(d.uri);
          return this.check(d.uri);
        }
        case 'textDocument/didChange': {
          const d = this.docs.get(params.textDocument.uri);
          if (d) { d.text = params.contentChanges[params.contentChanges.length - 1].text; d.version = params.textDocument.version; }
          return this.quickDiagnostics(params.textDocument.uri);
        }
        case 'textDocument/didSave': return this.check(params.textDocument.uri);
        case 'textDocument/didClose': this.docs.delete(params.textDocument.uri); return;
        case 'textDocument/documentSymbol': return this.reply(id, this.symbols(params.textDocument.uri));
        case 'textDocument/completion': return this.reply(id, this.completion(params));
        default:
          if (id !== undefined) this.fail(id, -32601, `method not found: ${method}`);
      }
    } catch (e) {
      if (id !== undefined) this.fail(id, -32603, String(e && e.stack || e));
    }
  }

  // ---- diagnostics
  quickDiagnostics(uri) {
    const d = this.docs.get(uri);
    if (!d) return;
    const fm = splitFrontmatter(d.text);
    const diags = [];
    if (fm.has && fm.unterminated) {
      diags.push({ range: { start: { line: 0, character: 0 }, end: { line: 0, character: 3 } }, severity: 1, source: 'bloodstro', message: 'unterminated frontmatter: missing closing `---`' });
    }
    this.local = this.local || new Map();
    this.local.set(uri, diags);
    this.publish(uri);
  }

  publish(uri) {
    const local = (this.local && this.local.get(uri)) || [];
    const cli = (this.cli && this.cli.get(uri)) || [];
    const hasLocal = local.length > 0;
    const d = this.docs.get(uri);
    this.notify('textDocument/publishDiagnostics', { uri, version: d ? d.version : undefined, diagnostics: hasLocal ? local : cli });
  }

  async check(uri) {
    const file = fileURLToPath(uri);
    if (!file.endsWith('.bstro')) return;
    const root = this.projectRoot(file);
    if (this.running.get(root)) { this.running.set(root, 'again'); return; }
    this.running.set(root, true);
    try {
      const getText = (f) => { const d = this.docs.get(pathToFileURL(f).href); if (d) return d.text; try { return fs.readFileSync(f, 'utf8'); } catch { return undefined; } };
      const r = await runCheck(root, this.bin);
      const byFile = parseCheckOutput(r.output, root, getText);
      this.cli = this.cli || new Map();
      const prev = this.published.get(root) || new Set();
      const now = new Set();
      for (const [f, ds] of byFile) { const u = pathToFileURL(f).href; now.add(u); this.cli.set(u, ds); }
      for (const u of prev) if (!now.has(u)) this.cli.set(u, []);
      this.published.set(root, now);
      const touched = new Set([...prev, ...now]);
      for (const u of touched) {
        if (this.docs.has(u) || byFile.has(fileURLToPath(u)) || prev.has(u)) this.publish(u);
      }
      if (r.code !== 0 && byFile.size === 0 && r.output.trim()) {
        this.notify('window/logMessage', { type: 1, message: `bloodstro check failed without file diagnostics:\n${r.output.slice(0, 2000)}` });
      }
    } catch (e) {
      this.notify('window/logMessage', { type: 1, message: `cannot run '${this.bin} check': ${e.message}` });
    } finally {
      const again = this.running.get(root) === 'again';
      this.running.delete(root);
      if (again) this.check(uri);
    }
  }

  // ---- symbols
  symbols(uri) {
    const d = this.docs.get(uri);
    if (!d) return [];
    const src = d.text;
    const lines = src.split('\n');
    const rng = (l, c0, c1) => ({ start: { line: l, character: c0 }, end: { line: l, character: c1 } });
    const fm = splitFrontmatter(src);
    const out = [];
    const K = { Module: 2, Class: 5, Field: 8, Function: 12, Variable: 13, Struct: 23, Property: 7, Object: 19, Namespace: 3 };
    if (fm.has) {
      const children = [];
      for (let i = 1; i < (fm.unterminated ? lines.length : fm.endLine); i++) {
        const l = lines[i];
        let m;
        if ((m = /^\s*import\s+([A-Za-z_]\w*)\s+from\s+"([^"]*)"/.exec(l))) children.push({ name: m[1], detail: m[2], kind: K.Module, range: rng(i, 0, l.length), selectionRange: rng(i, l.indexOf(m[1]), l.indexOf(m[1]) + m[1].length) });
        else if ((m = /^\s*(?:pub\s+)?struct\s+(\w+)/.exec(l))) {
          const s = { name: m[1], kind: K.Struct, range: rng(i, 0, l.length), selectionRange: rng(i, l.indexOf(m[1]), l.indexOf(m[1]) + m[1].length), children: [] };
          if (m[1] === 'Props') {
            const props = parseProps(src);
            for (const p of props) {
              const ln = lines.findIndex((x, k) => k >= i && new RegExp(`\\b${p.name}\\s*:`).test(x));
              const at = ln >= 0 ? lines[ln].search(new RegExp(`\\b${p.name}\\s*:`)) : 0;
              s.children.push({ name: p.name, detail: p.type + (p.default !== undefined ? ` = ${p.default}` : ''), kind: K.Field, range: rng(Math.max(ln, i), at, at + p.name.length), selectionRange: rng(Math.max(ln, i), at, at + p.name.length) });
            }
          }
          children.push(s);
        } else if ((m = /^\s*(?:pub\s+)?fn\s+(\w+)/.exec(l))) children.push({ name: m[1], kind: K.Function, range: rng(i, 0, l.length), selectionRange: rng(i, l.indexOf(m[1]), l.indexOf(m[1]) + m[1].length) });
        else if ((m = /^\s*(?:let|const)\s+(?:mut\s+)?([A-Za-z_]\w*)/.exec(l))) children.push({ name: m[1], kind: K.Variable, range: rng(i, 0, l.length), selectionRange: rng(i, l.indexOf(m[1]), l.indexOf(m[1]) + m[1].length) });
        else if ((m = /^\s*let\s*\{([^}]*)\}/.exec(l))) children.push({ name: `{ ${m[1].trim()} }`, kind: K.Variable, range: rng(i, 0, l.length), selectionRange: rng(i, 0, l.length) });
      }
      const endL = fm.unterminated ? lines.length - 1 : fm.endLine;
      out.push({ name: 'frontmatter', kind: K.Namespace, range: { start: { line: 0, character: 0 }, end: { line: endL, character: (lines[endL] || '').length } }, selectionRange: rng(0, 0, 3), children });
    }
    // template: components, slots, style, script (top-level scan, skipping style/script bodies)
    const start = fm.has && !fm.unterminated ? fm.fmLines : fm.has ? lines.length : 0;
    const re = /<(\/?)([A-Za-z_][\w.:-]*)([^>]*?)(\/?)>/g;
    const tmpl = lines.slice(start).join('\n');
    const offsets = []; let acc = 0;
    for (let i = start; i < lines.length; i++) { offsets.push(acc); acc += lines[i].length + 1; }
    const posOf = (o) => { let lo = 0, hi = offsets.length - 1; while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (offsets[mid] <= o) lo = mid; else hi = mid - 1; } return { line: start + lo, character: o - offsets[lo] }; };
    let m;
    while ((m = re.exec(tmpl))) {
      if (m[1]) continue;
      const name = m[2];
      const isRaw = name === 'style' || name === 'script';
      const comp = /^[A-Z]/.test(name) || (name.includes('.') );
      const slot = name === 'slot';
      if (!(isRaw || comp || slot)) continue;
      const s = posOf(m.index);
      let end = m.index + m[0].length;
      if (isRaw && !m[4]) {
        const close = tmpl.indexOf(`</${name}`, end);
        const ce = close >= 0 ? tmpl.indexOf('>', close) + 1 : tmpl.length;
        re.lastIndex = ce > 0 ? ce : tmpl.length;
        end = re.lastIndex;
      }
      const ex = posOf(end);
      const detail = (m[3].match(/\b(?:client:\w+|is:\w+|name="[^"]*")/g) || []).join(' ');
      const nameStart = posOf(m.index + 1);
      out.push({ name: slot ? (/name="([^"]*)"/.exec(m[3]) ? `slot ${/name="([^"]*)"/.exec(m[3])[1]}` : 'slot') : name, detail, kind: isRaw ? K.Object : slot ? K.Property : K.Class, range: { start: s, end: ex }, selectionRange: { start: nameStart, end: { line: nameStart.line, character: nameStart.character + name.length } } });
    }
    return out;
  }

  // ---- completion
  completion(params) {
    const uri = params.textDocument.uri;
    const d = this.docs.get(uri);
    if (!d) return null;
    const src = d.text;
    const lines = src.split('\n');
    const { line, character } = params.position;
    let offset = 0;
    for (let i = 0; i < line; i++) offset += (lines[i] || '').length + 1;
    offset += character;
    const file = fileURLToPath(uri);
    const root = this.projectRoot(file);
    const tag = tagAt(src, offset);
    if (!tag || tag.closing || tag.inValue) return null;
    const items = [];
    const fm = splitFrontmatter(src);
    if (tag.inName) {
      const comps = indexComponents(root);
      const imports = parseImports(src);
      const have = new Set(imports.map((i) => i.name));
      const prefix = src.slice(tag.nameStart, offset);
      const lastFm = fm.has && !fm.unterminated ? fm.endLine : -1;
      for (const c of comps) {
        if (!c.name.startsWith(prefix)) continue;
        const spec = rel(path.dirname(file), c.file);
        const item = {
          label: c.name,
          kind: 7,
          detail: `${c.island ? 'island ' : ''}${path.relative(root, c.file)}`,
          documentation: c.props.length ? 'Props: ' + c.props.map((p) => `${p.name}${p.required ? '' : '?'}: ${p.type}`).join(', ') : 'No props',
          insertText: c.name,
          textEdit: { range: { start: pos(src, tag.nameStart), end: pos(src, tag.nameEnd) }, newText: c.name },
        };
        if (!have.has(c.name)) {
          const importLine = `import ${c.name} from "${spec}"\n`;
          item.additionalTextEdits = fm.has && !fm.unterminated
            ? [{ range: { start: { line: lastFm, character: 0 }, end: { line: lastFm, character: 0 } }, newText: importLine }]
            : [{ range: { start: { line: 0, character: 0 }, end: { line: 0, character: 0 } }, newText: `---\n${importLine}---\n` }];
        }
        items.push(item);
      }
      for (const n of ['Fragment', 'slot']) if (n.startsWith(prefix)) items.push({ label: n, kind: 14, textEdit: { range: { start: pos(src, tag.nameStart), end: pos(src, tag.nameEnd) }, newText: n } });
      return { isIncomplete: false, items };
    }
    // attribute position
    const word = /[\w:-]*$/.exec(src.slice(tag.nameEnd, offset))[0];
    const wr = { start: pos(src, offset - word.length), end: pos(src, offset) };
    if (/^client:$/.test(word) || /^client:\w*$/.test(word)) {
      for (const v of CLIENT_VALUES) items.push({ label: `client:${v}`, kind: 14, textEdit: { range: wr, newText: `client:${v}` } });
      return { isIncomplete: false, items };
    }
    const isComp = /^[A-Z]/.test(tag.name) || tag.name.includes('.');
    if (isComp) {
      const imp = parseImports(src).find((i) => i.name === tag.name);
      let comp;
      if (imp) {
        const f = path.resolve(path.dirname(file), imp.spec);
        try { comp = { props: parseProps(fs.readFileSync(f, 'utf8')) }; } catch { /* fall through to index */ }
      }
      if (!comp) comp = indexComponents(root).find((c) => c.name === tag.name);
      if (comp) {
        for (const p of comp.props) {
          if (tag.attrs.includes(p.name)) continue;
          items.push({ label: p.name, kind: 5, detail: p.type + (p.default !== undefined ? ` = ${p.default}` : ''), sortText: (p.required ? '0' : '1') + p.name, documentation: p.required ? 'required' : 'optional', textEdit: { range: wr, newText: `${p.name}={$1}` }, insertTextFormat: 2 });
        }
      }
    }
    for (const [name, doc] of DIRECTIVES) {
      if (tag.attrs.includes(name)) continue;
      if (name === 'define:vars' && tag.name !== 'style') continue;
      if (name === 'is:global' && tag.name !== 'style') continue;
      if (name === 'is:inline' && tag.name !== 'script') continue;
      if (name.startsWith('client:') && !isComp) continue;
      items.push({ label: name, kind: 14, detail: 'directive', documentation: doc, sortText: '2' + name, textEdit: { range: wr, newText: /^(is:|client:(load|idle|visible|only))/.test(name) ? name : `${name}={$1}` }, insertTextFormat: 2 });
    }
    return { isIncomplete: false, items };
  }
}

function rel(fromDir, file) {
  let r = path.relative(fromDir, file).split(path.sep).join('/');
  if (!r.startsWith('.')) r = './' + r;
  return r;
}
function pos(src, offset) {
  const before = src.slice(0, offset).split('\n');
  return { line: before.length - 1, character: before[before.length - 1].length };
}

function main() {
  const out = (s) => process.stdout.write(`Content-Length: ${Buffer.byteLength(s)}\r\n\r\n${s}`);
  const server = new Server(out);
  let buf = Buffer.alloc(0);
  process.stdin.on('data', (chunk) => {
    buf = Buffer.concat([buf, chunk]);
    for (;;) {
      const he = buf.indexOf('\r\n\r\n');
      if (he < 0) return;
      const m = /Content-Length: *(\d+)/i.exec(buf.slice(0, he).toString('ascii'));
      if (!m) { buf = buf.slice(he + 4); continue; }
      const len = +m[1];
      if (buf.length < he + 4 + len) return;
      const body = buf.slice(he + 4, he + 4 + len).toString('utf8');
      buf = buf.slice(he + 4 + len);
      let msg;
      try { msg = JSON.parse(body); } catch { continue; }
      server.handle(msg);
    }
  });
  process.stdin.on('end', () => process.exit(0));
}

if (require.main === module) main();
module.exports = { Server };
