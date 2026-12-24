"""Loader API (Astro's Loader / LoaderContext / DataStore): a loader fills ctx.store from a JSON file with 3 entries;
the store persists in .bloodstro/data-store, so a second build with no change reports 0 updated (Astro:
store.set() returns false for an unchanged digest), and the entries equal Astro's file() loader for the same file."""
from lib import *
import html as H

SUSPECT = "content/src/loader.blood"
DATA = '[{"id": "a", "name": "A", "born": 1}, {"id": "b", "name": "B"}, {"id": "c", "name": "C", "born": 3}]\n'

PAGE = """---
export prerender = true
@derive(std.Json)
pub struct Person { name: str, born: u64 = 0 }
pub fn run() -> (bloodstro.content.LoadReport, Vec<str>) needs { std.sys.Fs } {
    let c = bloodstro.content.LoaderContext.open("people", ".bloodstro/data-store")
    let lines: Vec<str> = []
    try { bloodstro.content.file_loader(mut c, "src/data/people.json")? } catch { _ => lines.push("loader failed") }
    let r = try { c.finish()? } catch { _ => bloodstro.content.LoadReport { collection: "people", updated: 0, unchanged: 0, removed: 0, total: 0 } }
    let es: Vec<bloodstro.content.DataEntry<Person>> = try { bloodstro.content.store_entries<Person>(c.store)? } catch { _ => [] }
    for e in es { lines.push("people|${e.id}|${e.data.name}|${e.data.born}") }
    (r, lines)
}
let res = run()
let rep = res.0
---
<pre id="r">updated={rep.updated} unchanged={rep.unchanged} total={rep.total}</pre><pre id="e">{std.text.join(res.1, "\\n")}</pre>
"""

ASTRO_CONFIG = """
import { defineCollection, z } from 'astro:content';
import { file } from 'astro/loaders';
export const collections = { people: defineCollection({ loader: file('src/data/people.json'), schema: z.object({ name: z.string(), born: z.number().default(0) }) }) };
"""
ASTRO_PAGE = """---
import { getCollection } from 'astro:content';
const es = (await getCollection('people')).sort((a, b) => a.id < b.id ? -1 : 1);
---
<pre id="e">{es.map((e) => `people|${e.id}|${e.data.name}|${e.data.born}`).join('\\n')}</pre>
"""


def suites():
    tw = Twin("cloader")
    tw.build({"content.config.ts": ASTRO_CONFIG, "data/people.json": DATA}, {"l": ASTRO_PAGE})
    su = Suite(Site("content-loader", {"src/data/people.json": DATA, "src/pages/l.bstro": PAGE}, output="static"), "content_loader", SUSPECT)

    def grab(t, pid):
        m = re.search(r'<pre id="%s">(.*?)</pre>' % pid, t or "", re.S)
        return H.unescape(m.group(1)) if m else None

    def page_html(s):
        p = os.path.join(s.dir, "dist", "l", "index.html")
        return open(p).read() if os.path.exists(p) else ""

    def first(s):
        r = grab(page_html(s), "r")
        return r == "updated=3 unchanged=0 total=3", r
    su.t("loader: first build stores 3 entries (3 updated)", "Astro DataStore.set returns true for new entries", "updated=3 unchanged=0 total=3", first)

    def entries(s):
        o, a = grab(page_html(s), "e"), grab(tw.pages.get("l"), "e")
        return o is not None and o == a, "ours=%r astro=%r" % (o, a)
    su.t("loader: entries equal Astro's file() loader", "astro/loaders file()", "same entries", entries)

    def second(s):
        r = subprocess.run([BIN, "build"], cwd=s.dir, env=ENV, capture_output=True, text=True, timeout=600)
        got = grab(page_html(s), "r")
        return r.returncode == 0 and got == "updated=0 unchanged=3 total=3", "rc=%d %r" % (r.returncode, got)
    su.t("loader: second build with no change updates 0 entries", "Astro: unchanged digest, store.set returns false", "updated=0 unchanged=3 total=3", second)
    return [su]
