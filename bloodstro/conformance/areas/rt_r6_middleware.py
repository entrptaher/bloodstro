"""rt: U13 `astro:middleware` (`createContext`, `trySerializeLocals`) and `getOriginPathname` / `setOriginPathname`
(`astro/dist/core/routing/rewrite.js`) — computed context fields (url.pathname, originPathname, currentLocale,
preferredLocale, preferredLocaleList, routePattern, isPrerendered), trailing-slash/format origin normalization, and
locals serialization (JSON values and Astro's exact refusal message for `undefined`) vs the real Astro 7.5.3 modules."""
import json, subprocess
from lib import *

REF = ("astro:middleware -> astro/dist/core/middleware/index.js createContext, trySerializeLocals; "
       "astro/dist/core/routing/rewrite.js setOriginPathname, getOriginPathname")

PLAIN = ["en", "fr", "es"]
OBJ = ["en", {"path": "spanish", "codes": ["es", "es-AR"]}, {"path": "chinese", "codes": ["zh_Hant", "zh"]}]

CTX_CASES = [
    ("https://ex.test/", "", PLAIN, "en"),
    ("https://ex.test/fr/about?x=1#f", "fr-CA,fr;q=0.9,es;q=0.8", PLAIN, "en"),
    ("https://ex.test/spanish/deep", "es-AR,es;q=0.9,en;q=0.7", OBJ, "en"),
    ("https://ex.test/zh_hant/a", "zh-Hant;q=0.8, en;q=0.9", OBJ, "zh"),
    ("https://ex.test/FR/page", "*", PLAIN, "fr"),
    ("https://ex.test/a%20b/c%2Fd", "de;q=0.5,fr;q=0.5", PLAIN, "de"),
    ("https://ex.test/unprefixed", "", OBJ, "es"),
    ("https://ex.test/unprefixed", "de", OBJ, "es"),
    ("https://ex.test/unprefixed", "es;q=0.4,fr;q=0.8,en;q=1.0", PLAIN, "en"),
    ("https://ex.test/es", "es;q=1.5,fr", PLAIN, "en"),
    ("https://ex.test/SPANISH", "spanish", OBJ, "en"),
    ("https://ex.test", "fr;q=0.1,en;q=0.9", PLAIN, "fr"),
]

ORIGIN_PATHS = ["", "/", "/a/b", "/a/b/", "/a//b", "/fr/x/"]
TRAILINGS = [("always", ".Always"), ("never", ".Never"), ("ignore", ".Ignore")]
FORMATS = [("directory", ".Directory"), ("file", ".File"), ("preserve", ".Preserve")]

LOCALS_JSON = [
    '{"a":1,"b":[true,null,"x"],"c":{"nested":"ok"}}',
    '[1,2,3]',
    '"hello"',
    '42',
    '-3.5',
    'true',
    'false',
    'null',
    '{"u":"\\u00e9\\n\\""}',
    '{}',
    '[]',
]


def blood_q(s):
    return json.dumps(s, ensure_ascii=False)


def blood_locales(locales):
    items = []
    for l in locales:
        if isinstance(l, str):
            items.append('bloodstro.rt.i18n.Locale { path: %s, codes: [%s] }' % (blood_q(l), blood_q(l)))
        else:
            codes = ", ".join(blood_q(c) for c in l["codes"])
            items.append('bloodstro.rt.i18n.Locale { path: %s, codes: [%s] }' % (blood_q(l["path"]), codes))
    return "[" + ", ".join(items) + "]"


BLOOD_HELP = r"""
fn qs(s: str) -> str { bloodstro.rt.json_str(s) }

fn cat2(a: str, b: str) -> str { let out = a.clone(); out.push(b); out }

fn cat3(a: str, b: str, c: str) -> str { let out = a.clone(); out.push(b); out.push(c); out }

fn jstrs(items: Vec<str>) -> str {
    let parts: Vec<str> = []
    for s in items { parts.push(qs(s)) }
    "[${std.text.join(parts, ",")}]"
}

fn jmap_list(pairs: Vec<(str, str)>) -> str {
    let parts: Vec<str> = []
    for kv in pairs {
        let k = qs(kv.0)
        let v = kv.1
        parts.push("${k}:${v}")
    }
    "{${std.text.join(parts, ",")}}"
}

fn ser_out(id: str, val: str, is_err: bool) -> str {
    let k1 = qs(id)
    if is_err {
        let m = qs(val)
        return "${k1}:{\"ok\":false,\"err\":${m}}"
    }
    "${k1}:{\"ok\":true,\"json\":${val}}"
}

fn fields_json(f: bloodstro.rt.MwContextFields) -> str {
    let parts: Vec<str> = []
    parts.push(cat3(qs("url_path"), ":", qs(f.url_path)))
    parts.push(cat3(qs("origin_pathname"), ":", qs(f.origin_pathname)))
    parts.push(cat3(qs("get_origin_pathname"), ":", qs(f.get_origin_pathname)))
    parts.push(cat3(qs("current_locale"), ":", qs(f.current_locale)))
    parts.push(cat3(qs("preferred_locale"), ":", qs(f.preferred_locale)))
    parts.push(cat3(qs("preferred_locale_list"), ":", jstrs(f.preferred_locale_list)))
    parts.push(cat3(qs("route_pattern"), ":", qs(f.route_pattern)))
    let ip = if f.is_prerendered { "true" } else { "false" }
    parts.push(cat3(qs("is_prerendered"), ":", ip))
    cat2(cat2("{", std.text.join(parts, ",")), "}")
}

fn ser_row(id: str, raw: str) -> str {
    let v: Option<std.json.Value> = try { .Some(std.json.Value.parse(raw)?) } catch { _ => .None }
    match bloodstro.rt.try_serialize_locals(v) {
        .Ok(s) => ser_out(id, s, false),
        .Err(msg) => ser_out(id, msg, true),
    }
}

fn ser_none(id: str) -> str {
    match bloodstro.rt.try_serialize_locals(.None) {
        .Ok(s) => ser_out(id, s, false),
        .Err(msg) => ser_out(id, msg, true),
    }
}
"""


def build_blood_endpoint():
    lines = ["namespace site.api.mw", "", BLOOD_HELP.strip(), "", "pub const prerender: bool = false", "",
             "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {"]
    lines.append("    let ctx_rows: Vec<(str, str)> = []")
    for i, (url, acc, locs, dflt) in enumerate(CTX_CASES):
        lines.append("    ctx_rows.push((%s, fields_json(bloodstro.rt.create_context_fields(%s, %s, %s, %s))))" % (
            blood_q("c%d" % i), blood_q(url), blood_q(acc), blood_locales(locs), blood_q(dflt)))
    lines.append("    let orig_rows: Vec<(str, str)> = []")
    for pi, p in enumerate(ORIGIN_PATHS):
        for ti, (ts, tb) in enumerate(TRAILINGS):
            for fi, (fmt, fb) in enumerate(FORMATS):
                key = "o%d_%d_%d" % (pi, ti, fi)
                lines.append("    orig_rows.push((%s, qs(bloodstro.rt.set_origin_pathname(%s, %s, %s))))" % (
                    blood_q(key), blood_q(p), tb, fb))
    lines.append('    orig_rows.push(("raw_enc", qs(bloodstro.rt.get_origin_pathname("/a%20b/c%2Fd", .None))))')
    lines.append('    orig_rows.push(("stored_over", qs(bloodstro.rt.get_origin_pathname("/raw", .Some("/stored")))))')
    lines.append("    let ser_rows: Vec<str> = []")
    for i, raw in enumerate(LOCALS_JSON):
        lines.append("    ser_rows.push(ser_row(%s, %s))" % (blood_q("s%d" % i), blood_q(raw)))
    lines.append('    ser_rows.push(ser_none("undef"))')
    lines.append('    let parts: Vec<str> = [cat2(qs("ctx"), cat2(":", jmap_list(ctx_rows))), cat2(qs("origin"), cat2(":", jmap_list(orig_rows))), cat2(qs("locals"), cat2(":", cat2("{", cat2(std.text.join(ser_rows, ","), "}"))))]')
    lines.append('    http.Response.text(200, cat2("{", cat2(std.text.join(parts, ","), "}")))')
    lines.append("}")
    return "\n".join(lines) + "\n"


def node_script():
    return r"""
import { createContext, trySerializeLocals } from './node_modules/astro/dist/core/middleware/index.js';
import { setOriginPathname, getOriginPathname } from './node_modules/astro/dist/core/routing/rewrite.js';
const spec = JSON.parse(process.env.SPEC_JSON);
const out = { ctx: {}, origin: {}, locals: {} };
for (let i = 0; i < spec.ctxCases.length; i++) {
  const [url, acc, locs, dflt] = spec.ctxCases[i];
  const headers = acc ? { 'Accept-Language': acc } : {};
  const request = new Request(url, { headers });
  const ctx = createContext({ request, userDefinedLocales: locs, defaultLocale: dflt });
  out.ctx['c' + i] = {
    url_path: ctx.url.pathname,
    origin_pathname: ctx.originPathname,
    get_origin_pathname: getOriginPathname(request),
    current_locale: ctx.currentLocale ?? '',
    preferred_locale: ctx.preferredLocale ?? '',
    preferred_locale_list: ctx.preferredLocaleList,
    route_pattern: ctx.routePattern,
    is_prerendered: ctx.isPrerendered,
  };
}
for (let pi = 0; pi < spec.originPaths.length; pi++) {
  const p = spec.originPaths[pi];
  for (let ti = 0; ti < spec.trailings.length; ti++) {
    for (let fi = 0; fi < spec.formats.length; fi++) {
      const req = new Request('https://ex.test/');
      setOriginPathname(req, p || undefined, spec.trailings[ti], spec.formats[fi]);
      out.origin[`o${pi}_${ti}_${fi}`] = getOriginPathname(req);
    }
  }
}
out.origin.raw_enc = getOriginPathname(new Request('https://ex.test/a%20b/c%2Fd'));
out.origin.stored_over = (() => { const r = new Request('https://ex.test/raw'); setOriginPathname(r, '/stored', 'never', 'file'); return getOriginPathname(r); })();
for (let i = 0; i < spec.localsJson.length; i++) {
  const val = JSON.parse(spec.localsJson[i]);
  try { out.locals['s' + i] = { ok: true, json: JSON.parse(trySerializeLocals(val)) }; }
  catch (e) { out.locals['s' + i] = { ok: false, err: e.message }; }
}
try { out.locals.undef = { ok: true, json: JSON.parse(trySerializeLocals(undefined)) }; }
catch (e) { out.locals.undef = { ok: false, err: e.message }; }
console.log(JSON.stringify(out));
"""


def oracle():
    spec = dict(ctxCases=CTX_CASES, originPaths=ORIGIN_PATHS, trailings=[t[0] for t in TRAILINGS],
                formats=[f[0] for f in FORMATS], localsJson=LOCALS_JSON)
    env = dict(ENV, SPEC_JSON=json.dumps(spec))
    r = subprocess.run(["node", "--input-type=module", "-e", node_script()], cwd=ASTRO_DIR, env=env,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("node oracle failed: " + r.stderr[-500:])
    return json.loads(r.stdout)


def suites():
    s = Site("rt-r6-mw", {"src/pages/api/mw.blood": build_blood_endpoint()}, output="server")
    su = Suite(s, "rt_r6_middleware", "rt/src/mw_context.blood, rt/src/server.blood origin_pathname_of")
    cache = {}

    def results(s):
        if "b" not in cache:
            r = s.req("/api/mw")
            try:
                cache["b"] = json.loads(r.text) if r.status == 200 else {"_err": r.status, "_body": r.text[:300]}
            except Exception as e:
                cache["b"] = {"_err": "json", "_body": "%r %r" % (e, r.text[:400])}
        if "a" not in cache:
            cache["a"] = oracle()
        return cache["b"], cache["a"]

    def check(section, only_prefix=None):
        def f(s):
            b, a = results(s)
            if "_err" in b:
                return False, repr(b)
            rb, ra = b[section], a[section]
            if only_prefix:
                rb = {k: v for k, v in rb.items() if k.startswith(only_prefix)}
                ra = {k: v for k, v in ra.items() if k.startswith(only_prefix)}
            if rb == ra:
                return True, "equal (%d cases)" % len(ra)
            diffs = {k: [rb.get(k), ra.get(k)] for k in ra if rb.get(k) != ra.get(k)}
            return False, json.dumps(diffs, ensure_ascii=False)[:700]
        return f

    su.t("createContext computed fields (url/origin pathname, current/preferred locale(s), routePattern, isPrerendered) match astro:middleware",
         REF, "all 12 contexts deep equal", check("ctx"))
    su.t("setOriginPathname + getOriginPathname match rewrite.js across trailingSlash x format matrix and raw percent-encoded paths",
         REF, "all 54 matrix cases and raw path cases equal", check("origin"))
    su.t("trySerializeLocals serializes JSON locals identically to JSON.stringify", REF, "11 JSON values equal",
         check("locals", only_prefix="s"))
    su.t("trySerializeLocals(undefined) is refused with Astro's exact error message", REF, "exact error string",
         lambda s: (lambda b, a: (b["locals"]["undef"] == a["locals"]["undef"], repr(b["locals"]["undef"])))(
             results(s)[0], results(s)[1]))
    return [su]
