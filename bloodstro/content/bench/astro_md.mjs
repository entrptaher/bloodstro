// Time Astro 7's own markdown processor (satteri + Shiki) on the files the benchmark generated.
// Usage: node astro_md.mjs [dir] [astro-project-dir]
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const dir = process.argv[2] ?? '/tmp/bs-bench-posts';
const astro = process.argv[3] ?? process.env.ASTRO_DIR ?? new URL('../../../astro-compare', import.meta.url).pathname;
const mod = await import(pathToFileURL(path.join(astro, 'node_modules/@astrojs/markdown-satteri/dist/index.js')).href);
const files = fs.readdirSync(dir).filter((f) => f.endsWith('.md')).sort();
const bodies = files.map((f) => {
  const s = fs.readFileSync(path.join(dir, f), 'utf8');
  const m = s.match(/^---\n[\s\S]*?\n---\n/);
  return m ? s.slice(m[0].length) : s;
});
let t = performance.now();
const p = await mod.createSatteriMarkdownProcessor({});
const tInit = performance.now() - t;
await p.render(bodies[0]); // warm Shiki grammars
t = performance.now();
let bytes = 0;
for (const b of bodies) bytes += (await p.render(b)).code.length;
const tRender = performance.now() - t;
console.log(`astro satteri+shiki: files=${bodies.length} html_bytes=${bytes} init=${tInit.toFixed(0)} ms render=${tRender.toFixed(0)} ms`);
