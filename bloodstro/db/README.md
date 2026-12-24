# bloodstro.db

Astro DB for Bloodstro, on Blood's own `sql`, `bsqlite` (pure-Blood SQLite) and `pg` packages. Astro 7 removed `@astrojs/db`; this follows its last release, 0.21.3 (`~/.cache/bs-db/astro-db` holds a real install that the conformance areas diff against).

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

These functions need `sql.Db`. In seed files, `db execute` files and tests that is already provided. A page opens the database itself:

```
---
let rows = bloodstro.db.page(try {
    provide { sql.sqlite.Open(bloodstro.db.db_file(), .{}) } {
        site.lib.comments.load()?       // a function that needs { sql.Db } fails { sql.Error }
    }
})?
---
```

`db_file()` is `BLOODSTRO_DATABASE_FILE` or `.bloodstro/content.db` in the working directory. `page` logs a database failure and turns it into `std.Malformed` (a 500 answer). A site gets this package (and `sql`, `sql.sqlite`) when a file mentions `bloodstro.db` (see `patches/gen-uses-db.py`).

## The `bsdb` driver

`bash db/scripts/build.sh` builds `db/out/bsdb`. `bsdb <command> --root <project>` generates a workspace for the project's `db/config.blood` and `db/seed.blood` in `$BLOODSTRO_STORE/dbtool/ws`, builds it with `blood` (the first build on a machine takes about 45 s, later ones a few seconds) and runs it. Commands: `prepare` (recreate the local database and seed it), `ddl` (print the recreate statements).

## Tests

`TEST=1 bash db/scripts/build.sh` runs the unit tests. Conformance: `~/.cache/bs-db/conf.sh db_schema db_local db_query` (see `conformance/areas/db_*.py`).
