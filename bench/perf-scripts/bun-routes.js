import { readdirSync, statSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
const [root, port] = process.argv.slice(2);
const routes = {};
function walk(dir, rel) {
  for (const name of readdirSync(dir)) {
    const abs = join(dir, name), r = rel + '/' + name;
    if (statSync(abs).isDirectory()) { walk(abs, r); continue; }
    const f = Bun.file(abs);
    routes[r] = new Response(readFileSync(abs), { headers: { 'content-type': f.type } });
  }
}
walk(root, '');
Bun.serve({ port: Number(port), hostname: '127.0.0.1', routes, fetch() { return new Response('nf', { status: 404 }); } });
