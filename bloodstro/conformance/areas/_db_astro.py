"""A real Astro DB project (astro 6 + @astrojs/db 0.21.3) with the same schema and seed as runner/src/{config,seed}.blood.
`build_astro(variant)` runs `astro build` (which recreates .astro/content.db and seeds it, like the dev server) and returns
the path of the database file."""
import os, subprocess
import _db

PROJ = os.path.join(_db.CACHE, "astro-project")

CONFIG = {
 "v1": """import { column, defineDb, defineTable, sql } from 'astro:db';
const Author = defineTable({ columns: {
  id: column.number({ primaryKey: true }), name: column.text(), email: column.text({ unique: true, optional: true }) } });
const Comment = defineTable({ columns: {
  body: column.text(), flag: column.boolean({ default: true }), score: column.number({ default: 1.5 }),
  likes: column.number({ default: 3, optional: true }), at: column.date({ default: sql`CURRENT_TIMESTAMP` }),
  meta: column.json({ default: { a: 1 } }), note: column.text({ default: "it's" }),
  authorId: column.number({ references: () => Author.columns.id }),
}, indexes: [{ on: ['authorId', 'body'] }, { on: 'flag', unique: true, name: 'c_flag' }] });
export default defineDb({ tables: { Author, Comment } });
""",
 # v2: Comment loses `likes` and gains `bio`-like column `tag`, Author loses its unique email
 "v2": """import { column, defineDb, defineTable, sql } from 'astro:db';
const Author = defineTable({ columns: {
  id: column.number({ primaryKey: true }), name: column.text(), email: column.text({ optional: true }) } });
const Comment = defineTable({ columns: {
  body: column.text(), flag: column.boolean({ default: true }), score: column.number({ default: 1.5 }),
  tag: column.text({ optional: true }), at: column.date({ default: sql`CURRENT_TIMESTAMP` }),
  meta: column.json({ default: { a: 1 } }), note: column.text({ default: "it's" }),
  authorId: column.number({ references: () => Author.columns.id }),
}, indexes: [{ on: ['authorId', 'body'] }, { on: 'flag', unique: true, name: 'c_flag' }] });
export default defineDb({ tables: { Author, Comment } });
""",
}
SEED = """import { db, Author, Comment } from 'astro:db';
export default async function () {
  await db.insert(Author).values([{ id: 1, name: 'Ada', email: 'ada@example.com' }, { id: 2, name: 'Grace' }]);
  await db.insert(Comment).values([
    { body: 'first', authorId: 1, at: new Date('2024-01-02T03:04:05.000Z') },
    { body: "it's second", flag: false, authorId: 2, at: new Date('2024-02-03T00:00:00.000Z') },
  ]);
}
"""
PAGE = """---
import { db, Comment } from 'astro:db';
const rows = await db.select().from(Comment);
---
<html><body><pre>{JSON.stringify(rows)}</pre></body></html>
"""
CONFIG_FILE = "astro.config.mjs"


def write(variant="v1", seed=SEED, page=PAGE):
    os.makedirs(os.path.join(PROJ, "db"), exist_ok=True)
    os.makedirs(os.path.join(PROJ, "src", "pages"), exist_ok=True)
    nm = os.path.join(PROJ, "node_modules")
    if not os.path.lexists(nm):
        os.symlink(os.path.join(_db.ASTRO_DB, "node_modules"), nm)
    open(os.path.join(PROJ, CONFIG_FILE), "w").write(
        "import { defineConfig } from 'astro/config';\nimport db from '@astrojs/db';\nexport default defineConfig({ integrations: [db()] });\n")
    open(os.path.join(PROJ, "db", "config.ts"), "w").write(CONFIG[variant])
    open(os.path.join(PROJ, "db", "seed.ts"), "w").write(seed)
    open(os.path.join(PROJ, "src", "pages", "index.astro"), "w").write(page)


def build(variant="v1", seed=SEED, page=PAGE):
    """Returns (ok, log). The database is PROJ/.astro/content.db; dist/index.html holds what the page rendered."""
    write(variant, seed, page)
    r = subprocess.run(["node", "node_modules/.bin/astro", "build"], cwd=PROJ, capture_output=True, text=True, timeout=600)
    return r.returncode == 0, r.stdout + r.stderr


def db_path():
    return os.path.join(PROJ, ".astro", "content.db")

# the schema of the query/cli scenario (_db_scenario.py)
import _db_scenario as _S
CONFIG["q"] = _S.CONFIG_TS
