// Prints the statements @astrojs/db 0.21.3 (the last release; removed from Astro 7) runs to recreate the dev DB
// for the sample schema shared with bloodstro/db/tool/src/main.blood. Usage: node _db_ref.mjs <astro-db-dir>
import { pathToFileURL } from 'node:url';
import path from 'node:path';
const dir = process.argv[2];
const req = (p) => import(pathToFileURL(path.join(dir, 'node_modules/@astrojs/db/dist', p)).href);
const { column, defineTable, defineDb, sql } = await req('runtime/virtual.js');
const { dbConfigSchema } = await req('core/schemas.js');
const { getCreateTableQuery, getCreateIndexQueries, getDropTableIfExistsQuery } = await req('core/queries.js');
const Author = defineTable({ columns: {
  id: column.number({ primaryKey: true }),
  name: column.text(),
  email: column.text({ unique: true, optional: true }),
}});
const Comment = defineTable({ columns: {
  body: column.text(),
  flag: column.boolean({ default: true }),
  score: column.number({ default: 1.5 }),
  likes: column.number({ default: 3, optional: true }),
  at: column.date({ default: sql`CURRENT_TIMESTAMP` }),
  meta: column.json({ default: { a: 1 } }),
  note: column.text({ default: "it's" }),
  authorId: column.number({ references: () => Author.columns.id }),
}, indexes: [{ on: ['authorId', 'body'] }, { on: 'flag', unique: true, name: 'c_flag' }] });
const cfg = dbConfigSchema.parse(defineDb({ tables: { Author, Comment } }));
for (const [name, table] of Object.entries(cfg.tables)) {
  console.log(getDropTableIfExistsQuery(name));
  console.log(getCreateTableQuery(name, table));
  for (const q of getCreateIndexQueries(name, table)) console.log(q);
}
