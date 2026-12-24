"""Data collections: JSON/YAML/TOML glob loader, file() loader, custom loader, reference(), image().
Compared with Astro 7.5.3's content layer (glob/file loaders, reference(), z schema) on the same data files."""
from lib import *

SUSPECT = "content/src/data.blood, content/src/toml.blood"

AUTHORS = {
    "data/authors/jane.json": '{"name": "Jane", "born": 1980}\n',
    "data/authors/sam.yaml": "name: Sam\nborn: 1975\n",
    "data/authors/kim.toml": 'name = "Kim"\nborn = 1990\n',
}
DOGS = '[{"id": "rex", "name": "Rex", "born": 2019}, {"id": "bo", "name": "Bo"}]\n'
CATS = "tom:\n  name: Tom\n  born: 2015\nfelix:\n  name: Felix\n"
OWLS = '[hoot]\nname = "Hoot"\nborn = 2001\n[wise]\nname = "Wise"\n'
BOOKS = {
    "data/books/b1.json": '{"title": "One", "author": "jane", "cover": "./c.png"}\n',
    "data/books/b2.json": '{"title": "Two", "author": "sam", "cover": "./c.png"}\n',
}
# 1x1 png
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8cfc0f01f0005000201a5f645400000000049454e44ae426082")

ASTRO_CONFIG = """
import { defineCollection, reference, z } from 'astro:content';
import { glob, file } from 'astro/loaders';
const person = z.object({ name: z.string(), born: z.number().default(0) });
export const collections = {
  authors: defineCollection({ loader: glob({ pattern: '**/*.{json,yaml,toml}', base: './src/data/authors' }), schema: person }),
  dogs: defineCollection({ loader: file('src/data/dogs.json'), schema: person }),
  cats: defineCollection({ loader: file('src/data/cats.yaml'), schema: person }),
  owls: defineCollection({ loader: file('src/data/owls.toml'), schema: person }),
  books: defineCollection({ loader: glob({ pattern: '*.json', base: './src/data/books' }), schema: z.object({ title: z.string(), author: reference('authors'), cover: z.string() }) }),
  live: defineCollection({ loader: async () => [{ id: 'a', name: 'A', born: 1 }, { id: 'b', name: 'B' }], schema: person }),
};
"""

ASTRO_PAGE = """---
import { getCollection, getEntry, getEntries } from 'astro:content';
const lines = [];
for (const c of ['authors', 'dogs', 'cats', 'owls', 'live']) {
  const es = (await getCollection(c)).sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  for (const e of es) lines.push(`${c}|${e.id}|${e.data.name}|${e.data.born}`);
}
for (const b of (await getCollection('books')).sort((a, b) => a.id < b.id ? -1 : 1)) {
  const a = await getEntry(b.data.author);
  lines.push(`book|${b.id}|${b.data.title}|${b.data.author.id}|${a.data.name}`);
}
const es = await getEntries([{ collection: 'authors', id: 'sam' }, { collection: 'authors', id: 'jane' }]);
lines.push('ents|' + es.map((e) => e.id).join(',') + '|' + es.map((e) => e.collection).join(','));
const fl = await getCollection('authors', (e) => e.data.name.startsWith('J'));
lines.push('filt|' + fl.map((e) => e.id).join(','));
---
<pre>{lines.join('\\n')}</pre>
"""

BSTRO_PAGE = """---
export prerender = true
@derive(std.Json)
pub struct Person { name: str, born: u64 = 0 }
@derive(std.Json)
pub struct Book { title: str, author: bloodstro.content.Ref, cover: bloodstro.content.ImageRef }
pub fn starts_j(e: bloodstro.content.DataEntry<Person>) -> bool { e.data.name.starts_with("J") }
pub fn live_loader() -> Vec<bloodstro.content.RawEntry> {
    [bloodstro.content.RawEntry.new("a", "{\\"name\\": \\"A\\", \\"born\\": 1}", "live:a"), bloodstro.content.RawEntry.new("b", "{\\"name\\": \\"B\\"}", "live:b")]
}
let lines: Vec<str> = []
let authors: Vec<bloodstro.content.DataEntry<Person>> = bloodstro.content.data_collection<Person>("src/data/authors")?
for e in authors { lines.push("authors|${e.id}|${e.data.name}|${e.data.born}") }
let dogs: Vec<bloodstro.content.DataEntry<Person>> = bloodstro.content.file_collection<Person>("src/data/dogs.json")?
for e in dogs { lines.push("dogs|${e.id}|${e.data.name}|${e.data.born}") }
let cats: Vec<bloodstro.content.DataEntry<Person>> = bloodstro.content.file_collection<Person>("src/data/cats.yaml")?
for e in cats { lines.push("cats|${e.id}|${e.data.name}|${e.data.born}") }
let owls: Vec<bloodstro.content.DataEntry<Person>> = bloodstro.content.file_collection<Person>("src/data/owls.toml")?
for e in owls { lines.push("owls|${e.id}|${e.data.name}|${e.data.born}") }
let live: Vec<bloodstro.content.DataEntry<Person>> = bloodstro.content.collection_from<Person>(live_loader())?
for e in live { lines.push("live|${e.id}|${e.data.name}|${e.data.born}") }
let books: Vec<bloodstro.content.DataEntry<Book>> = bloodstro.content.data_collection<Book>("src/data/books")?
for b in books {
    let who: bloodstro.content.DataEntry<Person> = bloodstro.content.resolve_reference<Person>(bloodstro.content.glob_raw("src/data/authors")?, b.data.author, b.path, "author")?
    lines.push("book|${b.id}|${b.data.title}|${b.data.author.id}|${who.data.name}")
}
let auth = bloodstro.content.in_collection<Person>(bloodstro.content.data_collection<Person>("src/data/authors")?, "authors")
let es = bloodstro.content.get_entries<Person>(auth.clone(), [bloodstro.content.Ref { id: "sam" }, bloodstro.content.Ref { id: "jane" }])
let ids: Vec<str> = []
let cols: Vec<str> = []
for x in es { if x is .Some(e) { ids.push(e.id.clone()); cols.push(e.collection.clone()) } }
lines.push("ents|${std.text.join(ids, ",")}|${std.text.join(cols, ",")}")
let fl = bloodstro.content.filter_entries<Person>(auth, starts_j)
let fids: Vec<str> = []
for e in fl { fids.push(e.id.clone()) }
lines.push("filt|${std.text.join(fids, ",")}")
let cover0 = books[0].data.cover.clone()
let img = bloodstro.content.resolve_image("src/data/books/b1.json", cover0, "cover")?
lines.push("cover|${img.format}|${img.width}x${img.height}")
---
<pre>{std.text.join(lines, "\\n")}</pre>
"""


class Failing:
    """A fixture that must fail to build with a message naming the file and field."""
    site = None

    def __init__(self, name, files, needles, area="content_data"):
        self.site = Site(name, files, output="static")
        self.needles, self.area = needles, area

    def run(self):
        s = self.site
        ok = s.build()
        log = s.build_log
        found = all(n in log for n in self.needles)
        record(self.area, "data: bad entry fails the build naming %s" % " and ".join(self.needles),
               "Astro: content config error names the entry file and field", "build fails; log has %s" % self.needles,
               (not ok) and found, "built=%s log=%s" % (ok, tail(log)), suspect=SUSPECT)
        shutil.rmtree(s.dir, ignore_errors=True) if (not ok) and found else None


def suites():
    files = {k: v for k, v in AUTHORS.items()}
    files.update(BOOKS)
    files["data/dogs.json"] = DOGS
    files["data/cats.yaml"] = CATS
    files["data/owls.toml"] = OWLS
    tw = Twin("cdata")
    afiles = dict(files)
    afiles["content.config.ts"] = ASTRO_CONFIG
    tw.build(afiles, {"data": ASTRO_PAGE})
    bfiles = {"src/" + k: v for k, v in files.items()}
    bfiles["src/data/books/c.png"] = PNG
    bfiles["src/pages/data.bstro"] = BSTRO_PAGE
    su = Suite(Site("content-data", bfiles, output="static"), "content_data", SUSPECT)

    def lines_of(html):
        m = re.search(r"<pre[^>]*>(.*?)</pre>", html, re.S)
        import html as H
        return [l for l in H.unescape(m.group(1)).split("\n") if l] if m else None

    def part(prefix):
        def fn(s):
            r = s.get("/data")
            if r.status != 200:
                return False, "status %d: %s" % (r.status, r.text[:200])
            ours = lines_of(r.text)
            theirs = lines_of(tw.pages.get("data") or "")
            if theirs is None:
                return False, "Astro twin did not build: " + tail(tw.log, 800)
            o = [l for l in ours if l.startswith(prefix + "|")]
            t = [l for l in theirs if l.startswith(prefix + "|")]
            return sorted(o) == sorted(t) and len(o) > 0, "ours=%s astro=%s" % (o, t)
        return fn
    for prefix, what in [("authors", "glob loader over .json/.yaml/.toml, ids from file names"),
                         ("dogs", "file() loader: JSON array with ids"),
                         ("cats", "file() loader: YAML object keyed by id"),
                         ("owls", "file() loader: TOML tables keyed by id"),
                         ("live", "custom loader returning entries"),
                         ("book", "reference() resolved with getEntry"),
                         ("ents", "getEntries([ref, ref]) keeps the order and sets entry.collection"),
                         ("filt", "getCollection(name, filter) keeps the accepted entries")]:
        su.t("data: " + what, "docs.astro.build/en/guides/content-collections/ (glob, file, reference, custom loaders)",
             "same entries as Astro", part(prefix))
    su.t("data: image() helper reads format and size", "docs.astro.build/en/guides/content-collections/ (image() schema helper)",
         "cover|png|1x1", lambda s: ("cover|png|1x1" in (lines_of(s.get("/data").text) or []), s.get("/data").text[:300]))
    bad = dict(bfiles)
    bad["src/data/authors/bad.json"] = '{"born": "x"}\n'
    return [su, Failing("content-data-bad", bad, ["bad.json", "born"])]
