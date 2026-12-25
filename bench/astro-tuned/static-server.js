// Static file server for the tuned Astro track: what a skilled user ships for a prerendered Astro site on Bun.
//   usage: [WORKERS=n] bun static-server.js ROOT PORT        (also compiled: bun build --compile --aot static-server.js)
// Every file is read once at start together with its precompressed .br/.gz (precompress.mjs). A request costs one Map lookup and one
// prebuilt header object. Behaviour matches the nginx config of final.py: try_files $uri $uri.html $uri/index.html, 404 -> /404.html
// with status 404 (the SSR twin has no 404.html: plain 404 text then).
// Headers: Content-Type, Content-Encoding (br, else gzip, by Accept-Encoding), Vary: Accept-Encoding, ETag (+ 304 on If-None-Match),
//          Cache-Control: immutable for /_astro/ (content-hashed names), revalidate for everything else.
// WORKERS processes share the port with SO_REUSEPORT (Bun.serve reusePort): the kernel spreads connections, no proxy process.
import { readdirSync, statSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';

const [root, port] = process.argv.slice(2);
const workers = Number(process.env.WORKERS || 1);
if (workers > 1 && !process.env.TUNED_CHILD) {
  const self = process.execPath.endsWith('/bun') ? [process.execPath, Bun.main] : [process.execPath];
  const kids = [];
  for (let i = 0; i < workers; i++) kids.push(Bun.spawn([...self, root, port], { env: { ...process.env, TUNED_CHILD: '1' }, stdio: ['ignore', 'inherit', 'inherit'] }));
  for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { for (const k of kids) k.kill(); process.exit(0); });
  await new Promise(() => {});
}

const files = new Map(); // url path -> { type, id: {buf, h}, gz: {...}|null, br: {...}|null, etag }
const COMPRESSIBLE = /^(text\/|application\/(javascript|json|xml|manifest\+json)|image\/svg\+xml|image\/x-icon|image\/vnd\.microsoft\.icon)/;
function variant(buf, type, etag, enc, cache) {
  const h = { 'content-type': type, 'content-length': String(buf.length), vary: 'Accept-Encoding', etag, 'cache-control': cache };
  if (enc) h['content-encoding'] = enc;
  return { buf, h };
}
function walk(dir, rel) {
  for (const name of readdirSync(dir)) {
    const abs = join(dir, name), r = rel + '/' + name;
    if (statSync(abs).isDirectory()) { walk(abs, r); continue; }
    if (name.endsWith('.br') || name.endsWith('.gz')) continue;
    const buf = readFileSync(abs);
    const type = Bun.file(abs).type;
    const etag = '"' + createHash('md5').update(buf).digest('hex').slice(0, 16) + '"';
    const cache = r.startsWith('/_astro/') ? 'public, max-age=31536000, immutable' : 'public, max-age=0, must-revalidate';
    const f = { etag, id: variant(buf, type, etag, null, cache), gz: null, br: null };
    for (const [ext, enc] of [['.br', 'br'], ['.gz', 'gzip']]) {
      try { f[enc === 'br' ? 'br' : 'gz'] = variant(readFileSync(abs + ext), type, etag, enc, cache); } catch {}
    }
    files.set(r, f);
  }
}
walk(root, '');
const notFound = files.get('/404.html');
const lookup = (p) => files.get(p) ?? files.get(p + '.html') ?? files.get((p.endsWith('/') ? p : p + '/') + 'index.html');
function answer(f, req, status) {
  if (status === 200 && req.headers.get('if-none-match') === f.etag) return new Response(null, { status: 304, headers: { etag: f.etag } });
  const ae = req.headers.get('accept-encoding');
  const v = ae && f.br && ae.includes('br') ? f.br : ae && f.gz && ae.includes('gzip') ? f.gz : f.id;
  return new Response(req.method === 'HEAD' ? null : v.buf, { status, headers: v.h });
}
Bun.serve({
  port: Number(port), hostname: '127.0.0.1', reusePort: true,
  fetch(req) {
    const u = req.url;
    let p = u.slice(u.indexOf('/', 8));
    const q = p.indexOf('?'); if (q >= 0) p = p.slice(0, q);
    if (p.includes('%')) { try { p = decodeURIComponent(p); } catch { return new Response('bad request', { status: 400 }); } }
    const f = lookup(p);
    if (f) return answer(f, req, 200);
    return notFound ? answer(notFound, req, 404) : new Response('Not Found', { status: 404 });
  },
});
