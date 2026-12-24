"""Live collections (request-time loaders): getLiveCollection / getLiveEntry result shapes and Astro's error kinds and
messages (astro/dist/content/loaders/errors.js, runtime.js createGetLiveCollection): entries re-evaluated on every
request, merged cache hints (tags union, newest lastModified), validation / not-found / loader errors as values."""
from lib import *

SUSPECT = "content/src/live.blood"

PAGE = """---
export prerender = false
@derive(std.Json)
pub struct Prod { name: str, price: u64 = 0 }
pub fn mk(id: str, name: str, tag: str, lm: str) -> bloodstro.content.LiveRaw {
    bloodstro.content.LiveRaw { id: id.clone(), json: "{\\"name\\": \\"${name}\\"}", cache_hint: bloodstro.content.CacheHint { tags: [tag.clone()], last_modified: lm.clone() } }
}
let q = ctx.query_param("q") ?? "all"
let lines: Vec<str> = []
let load = bloodstro.content.LiveLoad { cache_hint: bloodstro.content.CacheHint { tags: ["products"], last_modified: "2024-02-01T00:00:00Z" } }
if q == "all" || q == "one" { load.entries.push(mk("a", "A", "p:a", "2024-01-02T00:00:00Z")) }
if q == "all" { load.entries.push(mk("b", "B", "p:a", "2024-03-01T00:00:00Z")) }
if q == "bad" { load.entries.push(bloodstro.content.LiveRaw.new("z", "{\\"price\\": 1}")) }
if q == "down" { load.error = "upstream 503" }
let r = bloodstro.content.get_live_collection<Prod>("products", load)
if r.error is .Some(e) {
    lines.push("error|${e.kind}|${e.message}")
} else {
    lines.push("count|${r.entries.len()}")
    lines.push("tags|${std.text.join(r.cache_hint.tags, ",")}")
    lines.push("lm|${r.cache_hint.last_modified}")
}
let found: Option<bloodstro.content.LiveRaw> = if q == "all" || q == "one" { .Some(mk("a", "A", "p:a", "")) } else { .None }
let er = bloodstro.content.get_live_entry<Prod>("products", "a", found, "")
if er.error is .Some(e) { lines.push("entry-error|${e.kind}|${e.message}") } else { lines.push("entry-ok") }
---
<pre>{std.text.join(lines, "\\n")}</pre>
"""


LIVE_CONFIG = """import { defineLiveCollection } from 'astro:content';
const thrower = { name: 'bank', loadCollection: async () => { throw new Error('blood bank offline'); }, loadEntry: async () => { throw new Error('x'); } };
const returner = { name: 'ret', loadCollection: async () => ({ error: new Error('returned failure') }), loadEntry: async () => undefined };
export const collections = { bank: defineLiveCollection({ loader: thrower }), ret: defineLiveCollection({ loader: returner }) };
"""
LIVE_PAGE_ASTRO = """---
import { getLiveCollection, getLiveEntry } from 'astro:content';
const a = await getLiveCollection('bank');
const b = await getLiveCollection('ret');
const c = await getLiveEntry('bank', 'a');
const d = await getLiveEntry('ret', 'zz');
---
<pre id="a">{a.error?.name}|{a.error?.message}</pre><pre id="b">{b.error?.name}|{b.error?.message}</pre><pre id="c">{c.error?.name}|{c.error?.message}</pre><pre id="d">{d.error?.name}|{d.error?.message}</pre>
"""
LIVE_PAGE_BLOOD = """---
export prerender = true
@derive(std.Json)
pub struct Unit { units: u64 = 0 }
pub fn show(e: Option<bloodstro.content.LiveError>) -> str { match e { .Some(x) => "${x.kind}|${x.message}", .None => "|" } }
let a = bloodstro.content.get_live_collection<Unit>("bank", bloodstro.content.LiveLoad { thrown: "blood bank offline" })
let b = bloodstro.content.get_live_collection<Unit>("ret", bloodstro.content.LiveLoad { error: "returned failure" })
let c = bloodstro.content.get_live_entry_thrown<Unit>("bank", "a")
let d = bloodstro.content.get_live_entry<Unit>("ret", "zz", .None, "")
---
<pre id="a">{show(a.error)}</pre><pre id="b">{show(b.error)}</pre><pre id="c">{show(c.error)}</pre><pre id="d">{show(d.error)}</pre>
"""


def suites():
    su = Suite(Site("content-live", {"src/pages/live.bstro": PAGE}, output="server"), "content_live", SUSPECT)

    def lines(s, q):
        import html as H
        r = s.get("/live?q=" + q)
        m = re.search(r"<pre[^>]*>(.*?)</pre>", r.text, re.S)
        return [l for l in H.unescape(m.group(1)).split("\n") if l] if m else ["status %d %s" % (r.status, r.text[:200])]

    su.t("live: entries re-evaluated per request, hints merged (tags union, newest lastModified)",
         "astro createGetLiveCollection: cacheHint merge", "count 2 / 1 for two requests; tags products,p:a; lastModified 2024-03-01",
         lambda s: (lines(s, "all")[:3] == ["count|2", "tags|products,p:a", "lm|2024-03-01T00:00:00Z"] and lines(s, "one")[0] == "count|1",
                    str(lines(s, "all")) + str(lines(s, "one"))))
    su.t("live: schema failure is a LiveCollectionValidationError value",
         "astro errors.js LiveCollectionValidationError", "error|LiveCollectionValidationError|**products → z** data does not match...",
         lambda s: (lines(s, "bad")[0].startswith("error|LiveCollectionValidationError|**products \u2192 z** data does not match the collection schema."), str(lines(s, "bad"))))
    su.t("live: a returned loader error passes through as is",
         "astro runtime.js: `{ error }` from loadCollection is returned as is", "error|Error|upstream 503",
         lambda s: (lines(s, "down")[0] == "error|Error|upstream 503", str(lines(s, "down"))))
    su.t("live: missing entry is LiveEntryNotFoundError with Astro's message",
         "astro errors.js LiveEntryNotFoundError", "entry-error|LiveEntryNotFoundError|Entry products \u2192 a was not found.",
         lambda s: ("entry-error|LiveEntryNotFoundError|Entry products \u2192 a was not found." in lines(s, "down") or "entry-error|LiveEntryNotFoundError|Entry products \u2192 a was not found." in lines(s, "bad"), str(lines(s, "bad"))))

    # loader errors: thrown vs returned, and getLiveEntry, compared with Astro's runtime on a prerendered page
    tw = Twin("clive")
    tw.build({"live.config.ts": LIVE_CONFIG}, {"l": LIVE_PAGE_ASTRO})
    su2 = Suite(Site("content-live-err", {"src/pages/l.bstro": LIVE_PAGE_BLOOD}, output="static"), "content_live", SUSPECT)

    def errs(s):
        import html as H
        def grab(t):
            return [H.unescape(x) for x in re.findall(r'<pre id="[a-d]">(.*?)</pre>', t or "", re.S)]
        o, a = grab(s.get("/l").text), grab(tw.pages.get("l"))
        return o == a and len(a) == 4, "ours=%s astro=%s" % (o, a)
    su2.t("live: thrown loader error gets 'Unexpected error loading collection <name>:', returned error passes through, entry errors match",
          "astro/dist/content/runtime.js createGetLiveCollection / createGetLiveEntry", "same name|message for 4 cases", errs)
    return [su, su2]
