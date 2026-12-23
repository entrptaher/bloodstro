'use strict';
// Adapter: `bloodstro check` text output -> LSP diagnostics.
//
// Formats understood (see cli/src/util.blood CompileError.show_text and cli/src/build.blood remap_line):
//   path:LINE:COL: error: message           (.bstro compile errors; also `warning`)
//   ... (in path.bstro:LINE:COL) / path.bstro:LINE  (blood check output remapped to the .bstro source)
// Lines/columns in the CLI are 1-based; LSP positions are 0-based.
const path = require('path');
const { spawn } = require('child_process');

const STRICT = /^(.+?\.(?:bstro|blood|md|mdx)):(\d+):(\d+): (error|warning|info|hint): (.*)$/;
const LOOSE = /([^\s()`'"<>]+\.(?:bstro|blood|md|mdx)):(\d+)(?::(\d+))?/;
const SEV = { error: 1, warning: 2, info: 3, hint: 4 };

function parseLine(line) {
  let m = STRICT.exec(line);
  if (m) return { file: m[1], line: +m[2], col: +m[3], severity: SEV[m[4]], message: m[5].trim() };
  m = LOOSE.exec(line);
  if (m) {
    const lower = line.toLowerCase();
    const severity = /\bwarning\b/.test(lower) ? 2 : 1;
    return { file: m[1], line: +m[2], col: m[3] ? +m[3] : 1, severity, message: line.trim() };
  }
  return null;
}

/**
 * @param {string} text   combined stdout+stderr of `bloodstro check`
 * @param {string} root   project root; relative file names resolve against it
 * @param {(file:string)=>string|undefined} [getText] optional source lookup, used to widen the range to the token at col
 * @returns {Map<string, object[]>} absolute path -> LSP Diagnostic[]
 */
function parseCheckOutput(text, root, getText) {
  const out = new Map();
  const seen = new Set();
  for (const raw of String(text).split(/\r?\n/)) {
    const d = parseLine(raw);
    if (!d) continue;
    const file = path.resolve(root, d.file);
    const key = `${file}:${d.line}:${d.col}:${d.message}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const line0 = Math.max(0, d.line - 1);
    const col0 = Math.max(0, d.col - 1);
    let endCol = col0 + 1;
    const src = getText && getText(file);
    if (typeof src === 'string') {
      const l = src.split('\n')[line0] || '';
      const rest = l.slice(col0);
      const w = /^[\w.:-]+/.exec(rest);
      endCol = col0 + (w ? w[0].length : Math.max(1, Math.min(1, rest.length)));
      if (col0 >= l.length) endCol = Math.max(col0, l.length);
    }
    const diag = {
      range: { start: { line: line0, character: col0 }, end: { line: line0, character: endCol } },
      severity: d.severity,
      source: 'bloodstro',
      message: d.message,
    };
    if (!out.has(file)) out.set(file, []);
    out.get(file).push(diag);
  }
  return out;
}

/** Runs `<bin> check <root>` and resolves with the combined output and exit code. */
function runCheck(root, bin = process.env.BLOODSTRO_BIN || 'bloodstro', opts = {}) {
  return new Promise((resolve, reject) => {
    const p = spawn(bin, ['check', root], { cwd: root, env: process.env, ...opts });
    let buf = '';
    p.stdout.on('data', (d) => (buf += d));
    p.stderr.on('data', (d) => (buf += d));
    p.on('error', reject);
    p.on('close', (code) => resolve({ output: buf, code }));
  });
}

module.exports = { parseCheckOutput, parseLine, runCheck };
