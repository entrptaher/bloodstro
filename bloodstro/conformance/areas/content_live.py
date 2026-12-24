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
    su.t("live: loader error is a LiveCollectionError value",
         "astro runtime.js: `{ error }` from loadCollection is returned as is", "error|LiveCollectionError|upstream 503",
         lambda s: (lines(s, "down")[0] == "error|LiveCollectionError|upstream 503", str(lines(s, "down"))))
    su.t("live: missing entry is LiveEntryNotFoundError with Astro's message",
         "astro errors.js LiveEntryNotFoundError", "entry-error|LiveEntryNotFoundError|Entry products \u2192 a was not found.",
         lambda s: ("entry-error|LiveEntryNotFoundError|Entry products \u2192 a was not found." in lines(s, "down") or "entry-error|LiveEntryNotFoundError|Entry products \u2192 a was not found." in lines(s, "bad"), str(lines(s, "bad"))))
    return [su]
