// Render a markdown body with Astro 7's own processor (satteri + Shiki). Prints HTML to stdout.
// Usage: node parity_ref.mjs file.md [astro-project-dir]
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const astro = process.argv[3] ?? process.env.ASTRO_DIR ?? new URL('../../../astro-compare', import.meta.url).pathname;
const mod = await import(pathToFileURL(path.join(astro, 'node_modules/@astrojs/markdown-satteri/dist/index.js')).href);
const p = await mod.createSatteriMarkdownProcessor({});
const r = await p.render(fs.readFileSync(process.argv[2], 'utf8'));
process.stdout.write(r.code);
process.stderr.write(JSON.stringify(r.metadata?.headings ?? []));
