// Same launcher as cluster.mjs, for `bun build --compile --aot`: the worker's import has a constant path, so the compiler can follow it.
// astro_tuned.py copies this file to dist-ssr/server/ and compiles it; the Astro entry is ./entry.mjs beside it.
import cluster from 'node:cluster';
import os from 'node:os';

const n = Number(process.env.WORKERS || os.availableParallelism());
if (cluster.isPrimary) {
  let stopping = false;
  // recording an order file (--aot-record-order): each worker writes its own file, the primary keeps BUN_AOT_ORDER_OUT
  const rec = process.env.BUN_AOT_ORDER_OUT;
  let id = 0;
  const spawnOne = () => cluster.fork(rec ? { BUN_AOT_ORDER_OUT: `${rec}.w${id++}` } : {}).on('exit', () => { if (!stopping) spawnOne(); });
  for (let i = 0; i < n; i++) spawnOne();
  for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { stopping = true; for (const w of Object.values(cluster.workers)) w.kill(); process.exit(0); });
} else {
  await import('./entry.mjs');
}
