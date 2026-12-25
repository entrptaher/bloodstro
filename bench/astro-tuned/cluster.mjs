// One Astro SSR server process per core, all accepting on one port. Works unchanged on Node and Bun.
//   usage: [WORKERS=n] <node|bun> cluster.mjs <path to dist-ssr/server/entry.mjs>   (HOST/PORT as for the @astrojs/node entry)
// Node: node:cluster, round-robin (the primary accepts and hands each connection to the next worker: even spread for keep-alive
//       clients; SCHED=none lets the workers accept themselves). Bun: node:cluster listens with SO_REUSEPORT, the kernel spreads
//       connections.
import cluster from 'node:cluster';
import os from 'node:os';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

const entry = process.argv[2];
const n = Number(process.env.WORKERS || os.availableParallelism());
if (cluster.isPrimary) {
  if (process.env.SCHED === 'none') cluster.schedulingPolicy = cluster.SCHED_NONE;
  const spawnOne = () => cluster.fork().on('exit', (_, code, sig) => { if (!stopping) spawnOne(); });
  let stopping = false;
  for (let i = 0; i < n; i++) spawnOne();
  for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => { stopping = true; for (const w of Object.values(cluster.workers)) w.kill(); process.exit(0); });
} else {
  await import(pathToFileURL(resolve(entry)).href);
}
