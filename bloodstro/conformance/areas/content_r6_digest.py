"""entry.digest, entry.filePath (Blood `file_path`) and entry.collection vs Astro 7.5.3 getCollection/getEntry
for glob (.md and .json) and file() loaders (xxh64 seed 0 hex of raw file contents; file() omits digest)."""
from lib import *

AREA = "content_r6_digest"
SUSPECT = "content/src/collection.blood, content/src/data.blood, content/src/loader.blood"
CITE = "https://docs.astro.build/en/reference/modules/astro-content/#entry-properties"

ALPHA = "---\ntitle: Alpha\n---\n\nBody of alpha.\n"
BETA = "---\ntitle: Beta\n---\n\nBody *beta*.\n"
ANN = '{"name":"Ann","age":30}\n'
BOB = '{"name":"Bob","age":25}\n'
MANY = '[{"id":"a","name":"A"},{"id":"b","name":"B"}]'

DATA_FILES = {
    "posts/alpha.md": ALPHA,
    "posts/beta.md": BETA,
    "data/people/ann.json": ANN,
    "data/people/bob.json": BOB,
    "data/many.json": MANY,
}

ASTRO_CFG = """
import { defineCollection } from 'astro:content';
import { glob, file } from 'astro/loaders';
export const collections = {
  posts: defineCollection({ loader: glob({ pattern: '**/*.md', base: './src/posts' }) }),
  people: defineCollection({ loader: glob({ pattern: '**/*.json', base: './src/data/people' }) }),
  many: defineCollection({ loader: file('src/data/many.json') }),
};
"""

ASTRO_PAGE = """---
import { getCollection, getEntry } from 'astro:content';
const lines = [];
for (const c of ['posts', 'people', 'many']) {
  const es = (await getCollection(c)).sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  for (const e of es) lines.push([e.collection, e.id, e.digest ?? '', e.filePath ?? '', 'digest' in e].join('|'));
}
const one = await getEntry('posts', 'alpha');
lines.push(['one', one.collection, one.digest ?? '', one.filePath ?? '', 'digest' in one].join('|'));
lines.sort();
---
<pre>{lines.join('\\n')}</pre>
"""

BSTRO_PAGE = """---
export prerender = true
@derive(std.Json)
pub struct Fm { title: str = "", name: str = "", age: u64 = 0, id: str = "" }
let lines: Vec<str> = []
let posts: Vec<bloodstro.content.Entry<Fm>> = bloodstro.content.collection<Fm>("src/posts")?
for e in posts {
    let has = !e.digest.is_empty()
    lines.push("${e.collection}|${e.id}|${e.digest}|${e.file_path}|${has}")
}
let people = bloodstro.content.in_collection<Fm>(bloodstro.content.data_collection<Fm>("src/data/people")?, "people")
for e in people {
    let has = !e.digest.is_empty()
    lines.push("${e.collection}|${e.id}|${e.digest}|${e.file_path}|${has}")
}
let many = bloodstro.content.in_collection<Fm>(bloodstro.content.file_collection<Fm>("src/data/many.json")?, "many")
for e in many {
    let has = !e.digest.is_empty()
    lines.push("${e.collection}|${e.id}|${e.digest}|${e.file_path}|${has}")
}
let loader = bloodstro.content.Loader.new()
let one = bloodstro.content.get_entry<Fm>("src/posts", "alpha", mut loader)?
if one is .Some(e) {
    let has = !e.digest.is_empty()
    lines.push("one|${e.collection}|${e.digest}|${e.file_path}|${has}")
}
lines.sort_by { a, b => a.cmp(b) }
---
<pre>{std.text.join(lines, "\\n")}</pre>
"""


def _lines(html):
    m = re.search(r"<pre[^>]*>(.*?)</pre>", html or "", re.S)
    import html as H
    return [l for l in H.unescape(m.group(1)).split("\n") if l] if m else None


def suites():
    tw = Twin("r6-digest")
    afiles = dict(DATA_FILES)
    afiles["content.config.ts"] = ASTRO_CFG
    tw.build(afiles, {"d": ASTRO_PAGE})
    bfiles = {"src/" + k: v for k, v in DATA_FILES.items()}
    bfiles["src/pages/d.bstro"] = BSTRO_PAGE
    su = Suite(Site("content-r6-digest", bfiles, output="static"), AREA, SUSPECT)

    def ours_lines(s):
        r = s.get("/d")
        return _lines(r.text) if r.status == 200 else None

    def cmp_prefix(prefix, must_eq=None):
        def f(s):
            o = ours_lines(s)
            t = _lines(tw.pages.get("d"))
            if o is None or t is None:
                return False, "ours=%s astro=%s blog=%s alog=%s" % (o, t, tail(s.build_log, 300), tail(tw.log, 600))
            op = [l for l in o if l.split("|")[0] == prefix]
            tp = [l for l in t if l.split("|")[0] == prefix]
            ok = op == tp and len(op) > 0 and (must_eq is None or op == must_eq)
            return ok, "ours=%s astro=%s" % (op, tp)
        return f

    def one(prefix, needle):
        def f(s):
            ok, msg = cmp_prefix(prefix)(s)
            lines = ours_lines(s)
            ex = _check_exact(lines, needle)
            return ok and ex, msg + " exact=%s" % ex
        return f

    su.t("glob .md getCollection matches entry.collection, digest (xxh64 of raw .md), filePath and digest presence",
         CITE, "identical lines and exact xxh64 hex 6be610bdcbe2f33c, filePath src/posts/alpha.md",
         one("posts", "posts|alpha|6be610bdcbe2f33c|src/posts/alpha.md|true"))

    su.t("glob .json data_collection matches entry.collection, digest (xxh64 of raw JSON bytes), filePath and digest presence",
         CITE, "identical lines and exact xxh64 hex c73ddab75499eb1e, filePath src/data/people/ann.json",
         one("people", "people|ann|c73ddab75499eb1e|src/data/people/ann.json|true"))

    su.t("file() file_collection matches entry.collection and filePath and omits digest like Astro (digest='')",
         CITE, "identical lines with empty digest and digest-in-entry false, filePath src/data/many.json",
         one("many", "many|a||src/data/many.json|false"))

    su.t("get_entry sets entry.collection, entry.digest and entry.file_path like Astro getEntry",
         CITE, "one line identical to Astro getEntry and exact xxh64 digest",
         one("one", "one|posts|6be610bdcbe2f33c|src/posts/alpha.md|true"))
    return [su]


def _check_exact(lines, needle):
    return lines is not None and needle in lines
