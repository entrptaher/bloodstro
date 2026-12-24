"""One query scenario, written twice: drizzle (what Astro DB exposes through `astro:db`) and Blood (bloodstro.db). Both print
`label` lines followed by one line per row: `_id|author|body|flag|score|note` (NULL as ~)."""

CONFIG_BLOOD = '''namespace db.config

pub fn config() -> bloodstro.db.DbConfig {
    bloodstro.db.define_db([
        bloodstro.db.define_table("Comment", [
            bloodstro.db.text("author"),
            bloodstro.db.text("body"),
            bloodstro.db.boolean("flag").default_bool(false),
            bloodstro.db.number("score").default_int(0),
            bloodstro.db.text("note").optional(),
        ]),
    ])
}
'''

SEED_BLOOD = '''namespace db.seed

pub fn seed() needs { sql.Db } fails { sql.Error } {
    let _ = bloodstro.db.insert("Comment").set("author", "ada").set("body", "one").set("score", 5i64).exec()?
    let _ = bloodstro.db.insert("Comment").set("author", "ada").set("body", "two").set("flag", true).set("score", 9i64).exec()?
    let _ = bloodstro.db.insert("Comment").set("author", "bob").set("body", "three").set("note", "n").exec()?
}
'''

CONFIG_TS = '''import { column, defineDb, defineTable } from 'astro:db';
const Comment = defineTable({ columns: {
  author: column.text(), body: column.text(), flag: column.boolean({ default: false }),
  score: column.number({ default: 0 }), note: column.text({ optional: true }) } });
export default defineDb({ tables: { Comment } });
'''

SEED_TS = '''import { db, Comment } from 'astro:db';
export default async function () {
  await db.insert(Comment).values([
    { author: 'ada', body: 'one', score: 5 },
    { author: 'ada', body: 'two', flag: true, score: 9 },
    { author: 'bob', body: 'three', note: 'n' },
  ]);
}
'''

PAGE_ASTRO = '''---
import { db, Comment, eq, ne, gt, gte, lt, and, or, like, isNull, isNotNull, inArray, notInArray, asc, desc, count } from 'astro:db';
const out = [];
const row = (r) => [r._id, r.author, r.body, r.flag, r.score, r.note ?? '~'].join('|');
const show = (label, rows) => { out.push(label); for (const r of rows) out.push(row(r)); };
const all = () => db.select().from(Comment).orderBy(asc(Comment._id));
show('all', await all());
show('ada by score desc', await db.select().from(Comment).where(eq(Comment.author, 'ada')).orderBy(desc(Comment.score)));
show('page 2 of size 1', await db.select().from(Comment).orderBy(asc(Comment._id)).limit(1).offset(1));
out.push('count ada score>4: ' + (await db.select({ n: count() }).from(Comment).where(and(gt(Comment.score, 4), eq(Comment.author, 'ada'))))[0].n);
out.push('count bob or score<6: ' + (await db.select({ n: count() }).from(Comment).where(or(eq(Comment.author, 'bob'), lt(Comment.score, 6))))[0].n);
show('first three', (await db.select().from(Comment).where(eq(Comment.body, 'three')).limit(1)));
show('first nope', (await db.select().from(Comment).where(eq(Comment.body, 'nope')).limit(1)));
show('in one,three', await db.select().from(Comment).where(inArray(Comment.body, ['one', 'three'])).orderBy(asc(Comment._id)));
show('not in one,three', await db.select().from(Comment).where(notInArray(Comment.body, ['one', 'three'])).orderBy(asc(Comment._id)));
show('note not null', await db.select().from(Comment).where(isNotNull(Comment.note)));
show('note null', await db.select().from(Comment).where(isNull(Comment.note)).orderBy(asc(Comment._id)));
show('like t%', await db.select().from(Comment).where(like(Comment.body, 't%')).orderBy(asc(Comment._id)));
show('ne ada', await db.select().from(Comment).where(ne(Comment.author, 'ada')));
show('gte 9', await db.select().from(Comment).where(gte(Comment.score, 9)));
show('inserted', await db.insert(Comment).values({ author: 'cy', body: 'four' }).returning());
const up = await db.update(Comment).set({ score: 100 }).where(eq(Comment.author, 'ada'));
out.push('updated ' + up.rowsAffected);
show('score 100', await db.select().from(Comment).where(eq(Comment.score, 100)).orderBy(asc(Comment._id)));
const del = await db.delete(Comment).where(eq(Comment.author, 'bob'));
out.push('deleted ' + del.rowsAffected);
const evil = "x'); DROP TABLE Comment; --";
await db.insert(Comment).values({ author: evil, body: 'b' });
show('evil back', await db.select().from(Comment).where(eq(Comment.author, evil)));
show('injection finds nothing', await db.select().from(Comment).where(eq(Comment.author, "ada' OR '1'='1")));
show('final', await all());
---
<html><body><pre>{out.join('\\n')}</pre></body></html>
'''

LIB_BLOOD = '''namespace site.lib.dbq

@derive(sql.Row)
pub struct Comment {
    pub _id: i64
    pub author: str
    pub body: str
    pub flag: bool
    pub score: i64
    pub note: Option<str>
}

fn row(r: Comment) -> str {
    let note = match r.note { .Some(n) => n.clone(), .None => "~" }
    "${r._id}|${r.author}|${r.body}|${r.flag}|${r.score}|$note"
}

fn show(mut out: Vec<str>, label: str, rows: Vec<Comment>) {
    out.push(label.clone())
    for r in rows { out.push(row(r)) }
}

fn all() -> Vec<Comment> needs { sql.Db } fails { sql.Error } {
    bloodstro.db.select("Comment").order_by(bloodstro.db.asc("_id")).all<Comment>()?
}

pub fn scenario() -> Vec<str> needs { sql.Db } fails { sql.Error } {
    let out: Vec<str> = []
    show(mut out, "all", all()?)
    show(mut out, "ada by score desc", bloodstro.db.select("Comment").filter(bloodstro.db.eq("author", "ada")).order_by(bloodstro.db.desc("score")).all<Comment>()?)
    show(mut out, "page 2 of size 1", bloodstro.db.select("Comment").order_by(bloodstro.db.asc("_id")).limit(1).offset(1).all<Comment>()?)
    let n1 = bloodstro.db.select("Comment").filter(bloodstro.db.and([bloodstro.db.gt("score", 4i64), bloodstro.db.eq("author", "ada")])).count()?
    out.push("count ada score>4: $n1")
    let n2 = bloodstro.db.select("Comment").filter(bloodstro.db.or([bloodstro.db.eq("author", "bob"), bloodstro.db.lt("score", 6i64)])).count()?
    out.push("count bob or score<6: $n2")
    show(mut out, "first three", bloodstro.db.select("Comment").filter(bloodstro.db.eq("body", "three")).limit(1).all<Comment>()?)
    show(mut out, "first nope", bloodstro.db.select("Comment").filter(bloodstro.db.eq("body", "nope")).limit(1).all<Comment>()?)
    let ids: [str] = ["one", "three"]
    show(mut out, "in one,three", bloodstro.db.select("Comment").filter(bloodstro.db.in_array("body", ids)).order_by(bloodstro.db.asc("_id")).all<Comment>()?)
    show(mut out, "not in one,three", bloodstro.db.select("Comment").filter(bloodstro.db.not_in_array("body", ids)).order_by(bloodstro.db.asc("_id")).all<Comment>()?)
    show(mut out, "note not null", bloodstro.db.select("Comment").filter(bloodstro.db.is_not_null("note")).all<Comment>()?)
    show(mut out, "note null", bloodstro.db.select("Comment").filter(bloodstro.db.is_null("note")).order_by(bloodstro.db.asc("_id")).all<Comment>()?)
    show(mut out, "like t%", bloodstro.db.select("Comment").filter(bloodstro.db.like("body", "t%")).order_by(bloodstro.db.asc("_id")).all<Comment>()?)
    show(mut out, "ne ada", bloodstro.db.select("Comment").filter(bloodstro.db.ne("author", "ada")).all<Comment>()?)
    show(mut out, "gte 9", bloodstro.db.select("Comment").filter(bloodstro.db.gte("score", 9i64)).all<Comment>()?)
    let made: Comment = bloodstro.db.insert("Comment").set("author", "cy").set("body", "four").returning_one<Comment>()?
    out.push("inserted")
    out.push(row(made))
    let up = bloodstro.db.update("Comment").set("score", 100i64).filter(bloodstro.db.eq("author", "ada")).exec()?
    out.push("updated $up")
    show(mut out, "score 100", bloodstro.db.select("Comment").filter(bloodstro.db.eq("score", 100i64)).order_by(bloodstro.db.asc("_id")).all<Comment>()?)
    let del = bloodstro.db.delete_from("Comment").filter(bloodstro.db.eq("author", "bob")).exec()?
    out.push("deleted $del")
    let evil = "x'); DROP TABLE Comment; --"
    let _ = bloodstro.db.insert("Comment").set("author", evil).set("body", "b").exec()?
    show(mut out, "evil back", bloodstro.db.select("Comment").filter(bloodstro.db.eq("author", evil)).all<Comment>()?)
    show(mut out, "injection finds nothing", bloodstro.db.select("Comment").filter(bloodstro.db.eq("author", "ada' OR '1'='1")).all<Comment>()?)
    show(mut out, "final", all()?)
    out
}
'''

PAGE_BLOOD = '''---
let lines: Vec<str> = bloodstro.db.page(try {
    provide { sql.sqlite.Open(bloodstro.db.db_file(), .{}) } {
        site.lib.dbq.scenario()?
    }
})?
---
<html><body><pre>{std.text.join(lines, "\\n")}</pre></body></html>
'''
