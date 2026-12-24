// Static file server for the benchmark's "Astro static output served by Bun" row (A5).
// usage: bun bun-static.js ROOT PORT [routes]   (env BUN_PROCS=N starts N processes on one port with reusePort)
// `routes` mode: Bun.serve static routes (one prebuilt Response per URL, identity only, the fastest Bun form: Bun's
// "static responses"); default mode: the fetch handler below with gzip negotiation.
// Same behaviour as the nginx config of final.py: try_files $uri $uri.html $uri/index.html, 404 -> /404.html (status 404),
// gzip for text types when the client accepts it. nginx compresses on the fly (level 5); here the gzip body is computed once per
// file and kept in memory (Astro at its best: nothing is recomputed per request). Files are read once at start.
import { readdirSync, statSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const [root, port, mode] = process.argv.slice(2);
const procs = Number(process.env.BUN_PROCS || 1);
if (procs > 1 && !process.env.BUN_CHILD) {
  for (let i = 0; i < procs; i++) Bun.spawn([process.execPath, ...process.argv.slice(1)], { env: { ...process.env, BUN_CHILD: '1' }, stdio: ['ignore', 'inherit', 'inherit'] });
  await new Promise(() => {});
}
const files = new Map(); // url path -> { type, buf, gz }
const TEXT = /^(text\/|application\/(javascript|json|xml)|image\/svg\+xml)/;
function walk(dir, rel) {
  for (const name of readdirSync(dir)) {
    const abs = join(dir, name), r = rel + '/' + name;
    if (statSync(abs).isDirectory()) { walk(abs, r); continue; }
    const type = Bun.file(abs).type.split(';')[0];
    const buf = readFileSync(abs);
    const gz = TEXT.test(type) && buf.length >= 256 ? Bun.gzipSync(buf, { level: 5 }) : null;
    files.set(r, { type: Bun.file(abs).type, buf, gz });
  }
}
walk(root, '');
const notFound = files.get('/404.html');
function lookup(p) {
  return files.get(p) ?? files.get(p + '.html') ?? files.get((p.endsWith('/') ? p : p + '/') + 'index.html');
}
function answer(f, req, status) {
  const gz = f.gz && (req.headers.get('accept-encoding') ?? '').includes('gzip');
  const h = { 'content-type': f.type, vary: 'Accept-Encoding' };
  if (gz) h['content-encoding'] = 'gzip';
  return new Response(req.method === 'HEAD' ? null : (gz ? f.gz : f.buf), { status, headers: h });
}
const routes = {};
if (mode === 'routes') {
  for (const [p, f] of files) {
    const r = new Response(f.buf, { headers: { 'content-type': f.type } });
    routes[p] = r;
    if (p.endsWith('/index.html')) { routes[p.slice(0, -10) || '/'] = r; if (p !== '/index.html') routes[p.slice(0, -11)] = r; }
    else if (p.endsWith('.html')) routes[p.slice(0, -5)] = r;
  }
}
Bun.serve({
  port: Number(port), hostname: '127.0.0.1', reusePort: procs > 1, routes,
  fetch(req) {
    let p;
    try { p = decodeURIComponent(new URL(req.url).pathname); } catch { return new Response('bad request', { status: 400 }); }
    const f = lookup(p);
    if (f) return answer(f, req, 200);
    return notFound ? answer(notFound, req, 404) : new Response('Not Found', { status: 404 });
  },
});
