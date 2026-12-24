// Same operations as src/main.blood through @astrojs/db's client stack (libSQL + drizzle, as `astro:db` builds it).
// usage: node bench.mjs <astro-db-dir> <db file> <n>
import { pathToFileURL } from 'node:url';
import path from 'node:path';
const [dir, file, nStr] = process.argv.slice(2);
const n = Number(nStr);
const req = (p) => import(pathToFileURL(path.join(dir, 'node_modules/@astrojs/db/dist', p)).href);
const { asDrizzleTable } = await req('runtime/index.js');
const { createClient } = await req('core/db-client/libsql-node.js');
const orm = await import(pathToFileURL(path.join(dir, 'node_modules/drizzle-orm/index.js')).href);
const { eq, gt, asc, count } = orm;
const t = process.hrtime.bigint;
let t0 = t();
const db = createClient({ url: pathToFileURL(file).href });
const Item = asDrizzleTable('Item', { columns: {
  id: { type: 'number', schema: { primaryKey: true } }, name: { type: 'text', schema: {} },
  score: { type: 'number', schema: {} }, tag: { type: 'text', schema: {} } } });
// same durability as sql.sqlite's default (WAL, synchronous=NORMAL); libSQL's file default is FULL (an fsync per commit)
await db.run(orm.sql.raw('PRAGMA journal_mode=WAL'));
await db.run(orm.sql.raw('PRAGMA synchronous=NORMAL'));
await db.select().from(Item).limit(1);
console.log('open', Number(t() - t0));
const rep = (op, t0, k) => console.log(op, Math.floor(Number(t() - t0) / k));
t0 = t();
for (let i = 0; i < n; i++) { const r = await db.select().from(Item).where(eq(Item.id, (i * 7919) % 10000 + 1)); if (r.length !== 1) throw new Error('x'); }
rep('point_select', t0, n);
t0 = t();
for (let i = 0; i < n / 10; i++) { const r = await db.select().from(Item).where(gt(Item.id, (i * 131) % 9000)).orderBy(asc(Item.id)).limit(100); if (r.length !== 100) throw new Error('x'); }
rep('range_100', t0, n / 10);
t0 = t();
for (let i = 0; i < n / 10; i++) await db.select({ n: count() }).from(Item).where(gt(Item.score, 500));
rep('count_where', t0, n / 10);
t0 = t();
for (let i = 0; i < n / 10; i++) await db.insert(Item).values({ name: 'n' + i, score: i, tag: 't' });
rep('insert_autocommit', t0, n / 10);
t0 = t();
const rows = []; for (let i = 0; i < 1000; i++) rows.push(db.insert(Item).values({ name: 'b' + i, score: i, tag: 'b' }));
await db.batch(rows);
rep('insert_1000_in_tx', t0, 1000);
