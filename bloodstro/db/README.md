# bloodstro.db

Astro DB for Bloodstro, on Blood's own `sql`, `bsqlite` (pure-Blood SQLite) and `pg` packages. Astro 7 removed `@astrojs/db`; this follows its last release, 0.21.3.

## Project layout

```
db/config.blood         namespace db.config; pub fn config() -> bloodstro.db.DbConfig
db/seed.blood           namespace db.seed;   pub fn seed() needs { sql.Db } fails { sql.Error }   (optional)
.bloodstro/content.db   the local database (Astro: .astro/content.db), recreated from the schema on every dev start and build
```

```blood
namespace db.config

pub fn config() -> bloodstro.db.DbConfig {
    bloodstro.db.define_db([
        bloodstro.db.define_table("Comment", [
            bloodstro.db.text("author"),
            bloodstro.db.text("body"),
            bloodstro.db.boolean("flag").default_bool(false),
            bloodstro.db.number("score").default_int(0),
            bloodstro.db.date("at").default_sql("CURRENT_TIMESTAMP"),
            bloodstro.db.json("meta").optional(),
            bloodstro.db.text("note").optional().unique(),
        ]).index(["author"], false),
    ])
}
```

Columns: `text number boolean date json`, then `.primary_key() .optional() .unique() .default_str/int/float/bool/date/json/sql(..) .references(table, column)`. Tables: `.index(on, unique)`, `.named_index(name, on, unique)`, `.foreign_key(columns, table, columns)`. A table without a primary key gets Astro's implicit `_id INTEGER PRIMARY KEY`. The DDL is byte for byte what `@astrojs/db` writes (`db_schema`). Dates are ISO 8601 text, json columns hold JSON text, booleans are 0/1.

## Queries

Every value is a bound parameter; table and column names are checked identifiers. Rows decode into your own `@derive(sql.Row)` structs.

```blood
@derive(sql.Row)
pub struct Comment { pub _id: i64, pub author: str, pub body: str, pub flag: bool, pub score: i64, pub note: Option<str> }

let rows: Vec<Comment> = bloodstro.db.select("Comment").filter(bloodstro.db.eq("author", "ada")).order_by(bloodstro.db.desc("score")).limit(10).all<Comment>()?
let n = bloodstro.db.select("Comment").filter(bloodstro.db.gt("score", 4i64)).count()?
let made: Comment = bloodstro.db.insert("Comment").set("author", "cy").set("body", "hi").returning_one<Comment>()?
let changed = bloodstro.db.update("Comment").set("score", 100i64).filter(bloodstro.db.eq("author", "ada")).exec()?
let gone = bloodstro.db.delete_from("Comment").filter(bloodstro.db.eq("author", "bob")).exec()?
```

Predicates: `eq ne gt gte lt lte like is_null is_not_null in_array not_in_array and or`; ordering `asc desc`. Integer literals need a type (`4i64`). `update` and `delete_from` without `.filter` fail with `Usage` unless you write `.all_rows()`. `bloodstro.db.now_iso()` is `new Date().toISOString()`.

These functions need `sql.Db`. Seed files, `db execute` files and tests already have it. A site gets this package (and
`sql`, `sql.sqlite`) when one of its sources mentions `bloodstro.db`: `bloodstro/cli/src/gen.blood` copies `db` and `db/hrana`
into the generated project and adds them to its workspace. The generated main opens one pool per server process
(`.bloodstro/content.db`, or `BLOODSTRO_DATABASE_FILE`) and every page, prerendered or on demand, runs inside it.
Page frontmatter queries directly, and a failure answers 500:

```
---
let rows: Vec<site.lib.cm.Row> = bloodstro.db.select("Comment").all<site.lib.cm.Row>()?
---
```

Endpoints, actions and middleware are your own Blood files: give the handler `needs { sql.Db }` and it gets the same pool.

```blood
pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response needs { sql.Db } {
    let r = try { bloodstro.db.insert("Comment").set("author", "zed").set("body", ctx.body_text()).exec()? }
    if r is .Ok(_) { http.Response.text(200, "ok") } else { http.Response.text(500, "db error") }
}
```

Transactions (Astro: `db.transaction`): every write inside commits together, and a failure rolls all of them back. Use the `_in(mut tx)` forms (`all_in`, `count_in`, `exec_in`) inside `sql.tx_write`. A plain call inside the block would wait for the writer the transaction holds.

```blood
let n = sql.tx_write(|mut tx: sql.Tx| -> i64 {
    let _ = bloodstro.db.insert("Comment").set("author", "a").set("body", "1").exec_in(mut tx)?
    bloodstro.db.update("Comment").set("score", 2i64).filter(bloodstro.db.eq("author", "a")).exec_in(mut tx)?
})?
```

`bloodstro.db.batch([..])` runs built queries in one transaction. A page that runs outside the generated main (a
standalone Blood program, a test) opens the database itself: `bloodstro.db.page(try { provide { sql.sqlite.Open(bloodstro.db.db_file(), .{}) } { ... } })?`, where `page` logs a database failure and fails, which generated site code answers with a 500.

Typed rows: `bsdb structs --root <project>` writes `.bloodstro/db/rows.blood` with one `@derive(sql.Row)` struct per table (`db.rows.Comment`).

## The `bsdb` driver

`bash bloodstro/db/scripts/build.sh` builds `bloodstro/db/out/bsdb`. `bsdb <command> --root <project>` generates a workspace for the project's `db/config.blood` and `db/seed.blood` under `<store>/dbtool/<framework key>/ws` (the store is `$BLOODSTRO_STORE`, else `~/.cache/bloodstro/store`), builds it with `blood` (the first build on a machine takes about 45 s, later ones a few seconds) and runs it. Commands: `prepare` (recreate the local database and seed it), `ddl` (print the recreate statements), `structs`, `push [--dry-run] [--force-reset]`, `verify [--json]`, `execute <file> [--remote]`, `shell --query <sql> [--remote]`. Remotes come from `BLOODSTRO_DB_REMOTE_URL` (or `DATABASE_URL`): a SQLite file (`file:x.db`), PostgreSQL (`postgres://user:password@host/db`), or libSQL over HTTP (`libsql://`, `https://`, `http://`, with the token in `BLOODSTRO_DB_APP_TOKEN`).

Performance (`bash bloodstro/db/bench/run.sh <dbbench binary> <astro-db dir>`: 10,000 rows, median of 5, compared with @astrojs/db's libSQL + drizzle on the same file, both in WAL mode): a point select takes 6.4 µs (vs 118 µs), a 100-row range 61 µs (vs 749 µs), an autocommit insert 17 µs (vs 99 µs), and peak RSS is 9.4 MB (vs 322 MB).

## Pages on a remote database

A built server reads its database provider when the process starts (generated main): `BLOODSTRO_DB_REMOTE_URL` (or `DATABASE_URL`) unset or `file:` uses the local SQLite file; `postgres://...` a PostgreSQL pool (`sql.pg`); `libsql://`, `https://`, `http://` libSQL over HTTP with `BLOODSTRO_DB_APP_TOKEN`. The same pages and endpoints run on all three. `bloodstro build` prerenders against the remote when the variable is set during the build. Push the schema first with `bloodstro db push` (same variable). An unreachable remote answers 500 and logs a database error; the server keeps running. Conformance area: `db_remote.py`.

## Sessions in Redis

`session: SessionConfig { enabled: true, driver: "redis" }` keeps each session in one Redis key (`bloodstro:session:<id>`, JSON value, expiry = `ttl_seconds`, renewed on every write). The URL comes from `BLOODSTRO_REDIS_URL`, else `REDIS_URL`, else `redis://127.0.0.1:6379/0` (`rediss://` for TLS). It needs no database in the site. If Redis is down, pages still answer and the failed read or write is logged. Package `db/rsession`; with `driver: "redis"` in the config, `bloodstro/cli/src/gen.blood` copies that package into the generated project, writes `site/redis_session.blood` (which calls `bloodstro.db.rsession`) and makes the generated server load a session before the gate and save it before the response is sealed. Conformance area: `db_redis.py`.

## Tests

```text
TEST=1 bash bloodstro/db/scripts/build.sh                              # unit tests, from a private workspace copy
ONLY=db_schema,db_local,db_query bash bloodstro/conformance/run.sh     # black-box areas (conformance/areas/db_*.py)
```

`build.sh` also builds `bloodstro/db/out/bsdb`; the conformance areas diff against a real `@astrojs/db` 0.21.3
install kept in `~/.cache/bs-db/astro-db`.
