'use strict';
// Light-weight .bstro structure helpers shared by the LSP server (no Blood parsing, just the shapes the CLI documents).
const fs = require('fs');
const path = require('path');

/** Splits frontmatter. Mirrors cli/src/parse.blood split_frontmatter: fence `---` alone on line 1, closed by a line that is only `---`. */
function splitFrontmatter(src) {
  const lines = src.split('\n');
  if (lines[0].trim() !== '---') return { has: false, fmLines: 0, front: '', unterminated: false };
  for (let i = 1; i < lines.length; i++) {
    if (lines[i].trim() === '---') return { has: true, fmLines: i + 1, front: lines.slice(1, i).join('\n'), unterminated: false, endLine: i };
  }
  return { has: true, fmLines: lines.length, front: lines.slice(1).join('\n'), unterminated: true };
}

/** Parses `struct Props { a: T, b: U = x }` (fields comma or newline separated, optional defaults). */
function parseProps(src) {
  const { front } = splitFrontmatter(src);
  const m = /\bstruct\s+Props\s*\{/.exec(front);
  if (!m) return [];
  let depth = 1, i = m.index + m[0].length;
  const start = i;
  for (; i < front.length && depth > 0; i++) {
    const c = front[i];
    if (c === '{') depth++;
    else if (c === '}') depth--;
  }
  const body = front.slice(start, i - 1);
  // split on top-level commas / newlines (ignore <>, (), [], {} nesting and strings)
  const fields = [];
  let cur = '', d = 0, inStr = false;
  for (let k = 0; k < body.length; k++) {
    const c = body[k];
    if (inStr) { cur += c; if (c === '\\') cur += body[++k] || ''; else if (c === '"') inStr = false; continue; }
    if (c === '"') { inStr = true; cur += c; continue; }
    if ('<([{'.includes(c)) d++;
    else if ('>)]}'.includes(c) && !(c === '>' && body[k - 1] === '=')) d--;
    if ((c === ',' || c === '\n') && d <= 0) { fields.push(cur); cur = ''; d = 0; continue; }
    cur += c;
  }
  fields.push(cur);
  const props = [];
  for (const f of fields) {
    const mm = /^\s*(?:pub\s+)?([A-Za-z_]\w*)\s*:\s*([^=]+?)\s*(?:=\s*(.+?))?\s*$/s.exec(f.replace(/\/\/.*$/gm, ''));
    if (!mm) continue;
    props.push({ name: mm[1], type: mm[2].trim(), default: mm[3] ? mm[3].trim() : undefined, required: mm[3] === undefined && !/^Option</.test(mm[2].trim()) });
  }
  return props;
}

function* walk(dir) {
  let ents;
  try { ents = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
  for (const e of ents) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) yield* walk(p);
    else if (e.name.endsWith('.bstro')) yield p;
  }
}

const COMPONENT_DIRS = ['src/components', 'src/islands', 'src/layouts'];

/** Components discoverable under the project. Island = lives in src/islands. */
function indexComponents(root) {
  const out = [];
  for (const d of COMPONENT_DIRS) {
    for (const file of walk(path.join(root, d))) {
      let text = '';
      try { text = fs.readFileSync(file, 'utf8'); } catch { continue; }
      out.push({ name: path.basename(file, '.bstro'), file, dir: d, island: d === 'src/islands', props: parseProps(text) });
    }
  }
  return out.sort((a, b) => a.name.localeCompare(b.name));
}

/** `import Name from "path"` bindings in the frontmatter. */
function parseImports(src) {
  const { front } = splitFrontmatter(src);
  const out = [];
  const re = /^\s*import\s+([A-Za-z_]\w*)\s+from\s+"([^"]+)"/gm;
  let m;
  while ((m = re.exec(front))) out.push({ name: m[1], spec: m[2] });
  return out;
}

/**
 * Locates the open tag (if any) that contains `offset`.
 * Returns {name, nameStart, nameEnd, attrs} for the tag being written, `{closing:true}` for `</`, or null.
 */
function tagAt(src, offset) {
  const fm = splitFrontmatter(src);
  let i = 0;
  if (fm.has && !fm.unterminated) {
    const lines = src.split('\n').slice(0, fm.fmLines);
    i = lines.join('\n').length + 1;
  } else if (fm.has) return null;
  let tag = null, quote = '', brace = 0, raw = '';
  for (; i < offset; i++) {
    const c = src[i];
    if (raw) {
      if (src.startsWith('</' + raw, i)) { raw = ''; } else continue;
    }
    if (tag) {
      if (quote) { if (c === quote) quote = ''; continue; }
      if (brace) { if (c === '{') brace++; else if (c === '}') brace--; else if (c === '"') { quote = '"'; } continue; }
      if (c === '"' || c === "'") { quote = c; continue; }
      if (c === '{') { brace = 1; continue; }
      if (c === '>') {
        if (/^(style|script)$/.test(tag.name) && src[i - 1] !== '/') raw = tag.name;
        tag = null;
      }
      continue;
    }
    if (c === '<' && i + 1 <= src.length) {
      if (src.startsWith('<!--', i)) { const e = src.indexOf('-->', i); if (e < 0 || e >= offset) return null; i = e + 2; continue; }
      const n = src[i + 1];
      if (n === '/') { const e = src.indexOf('>', i); if (e < 0 || e >= offset) return { closing: true, start: i }; i = e; continue; }
      if (i + 1 === offset || (n !== undefined && /[A-Za-z_>]/.test(n))) {
        const m = /^[A-Za-z_][\w.:-]*/.exec(src.slice(i + 1, offset));
        tag = { start: i, name: m ? m[0] : '', nameStart: i + 1, nameEnd: i + 1 + (m ? m[0].length : 0) };
        if (n === '>' && i + 1 !== offset) tag = null;
        else i = tag.nameEnd - 1;
      }
    }
  }
  if (!tag) return null;
  if (quote || brace) return { ...tag, inValue: true };
  const text = src.slice(tag.nameEnd, offset);
  tag.attrs = [...text.matchAll(/(?:^|\s)([A-Za-z_][\w:-]*)(?==|\s|$)/g)].map((m) => m[1]);
  tag.inName = offset <= tag.nameEnd;
  return tag;
}

module.exports = { splitFrontmatter, parseProps, indexComponents, parseImports, tagAt };
