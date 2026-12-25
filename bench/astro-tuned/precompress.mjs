// Write .br (brotli q11) and .gz (gzip 9) beside every compressible file of a static build, the way a CDN or nginx gzip_static expects.
//   usage: node precompress.mjs ROOT        (idempotent; files under 256 B and already-compressed formats are left alone)
import { readdirSync, readFileSync, writeFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { brotliCompressSync, gzipSync, constants } from 'node:zlib';

const TEXT = /\.(html|css|js|mjs|json|xml|svg|txt|webmanifest|map|ico)$/;
let n = 0, raw = 0, br = 0;
(function walk(dir) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) { walk(p); continue; }
    if (!TEXT.test(name)) continue;
    const buf = readFileSync(p);
    if (buf.length < 256) continue;
    const b = brotliCompressSync(buf, { params: { [constants.BROTLI_PARAM_QUALITY]: 11, [constants.BROTLI_PARAM_SIZE_HINT]: buf.length } });
    writeFileSync(p + '.br', b);
    writeFileSync(p + '.gz', gzipSync(buf, { level: 9 }));
    n++; raw += buf.length; br += b.length;
  }
})(process.argv[2]);
console.log(`precompressed ${n} files: ${raw} B -> ${br} B brotli`);
