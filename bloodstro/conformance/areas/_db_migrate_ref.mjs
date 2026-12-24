// Runs @astrojs/db's getMigrationQueries (0.21.3) from a snapshot of schema A to schema B. Usage: node _db_migrate_ref.mjs <astro-db-dir> <old.json> <new.json> [reset]
// each JSON file is { tables: {...} } as `astro:db` defineDb() returns it (the test harness evaluates db/config.ts first)
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
const [dir, oldF, newF, reset] = process.argv.slice(2);
const req = (p) => import(pathToFileURL(path.join(dir, 'node_modules/@astrojs/db/dist', p)).href);
const { dbConfigSchema } = await req('core/schemas.js');
const { getMigrationQueries, createCurrentSnapshot } = await req('core/cli/migration-queries.js');
const load = async (f) => {
  const mod = await import(pathToFileURL(path.resolve(f)).href);
  return createCurrentSnapshot(dbConfigSchema.parse(mod.default));
};
try {
  const r = await getMigrationQueries({ oldSnapshot: await load(oldF), newSnapshot: await load(newF), reset: reset === 'reset' });
  console.log(JSON.stringify({ queries: r.queries, confirmations: r.confirmations.map((c) => c.replace(/\u001b\[[0-9;]*m/g, '')) }));
} catch (e) {
  console.log(JSON.stringify({ error: String(e.message).replace(/\u001b\[[0-9;]*m/g, '') }));
}
