"""rt: U7 `astro:i18n` helpers (`pathHasLocale`, `getRelativeLocaleUrlList`, `getAbsoluteLocaleUrlList`,
`normalizeTheLocale`, `toCodes`, `toPaths`) — a matrix of locale shapes (string locales, {path, codes} objects,
mixed arrays), routing flags, base, trailingSlash, build.format, site and domains, diffed against the exact Astro
7.5.3 modules backing `astro:i18n` (`astro/dist/i18n/index.js`, `astro/dist/i18n/path.js`) plus live `Ctx` wrappers."""
import json, subprocess
from lib import *

REF = ("astro:i18n (virtual-modules/i18n.js) -> astro/dist/i18n/index.js getLocaleRelativeUrlList, "
       "getLocaleAbsoluteUrlList, toCodes, toPaths; astro/dist/i18n/path.js pathHasLocale, normalizeTheLocale")

LOCALE_SETS = {
    "plain": ["en", "fr", "de"],
    "paths": ["en", {"path": "spanish", "codes": ["es", "es-AR"]}, "fr"],
    "mixedobj": [{"path": "portuguese", "codes": ["pt-BR", "pt"]}, "en"],
    "underscore": [{"path": "chinese", "codes": ["zh_Hant", "zh"]}, "fr_CA"],
}

CONFIGS = [
    dict(id="c0", set="plain", default="en", pdl=False, base="/", ts="ignore", fmt="directory", site="https://site.test"),
    dict(id="c1", set="paths", default="en", pdl=True, base="/docs", ts="always", fmt="directory", site="https://site.test"),
    dict(id="c2", set="paths", default="es", pdl=False, base="/", ts="never", fmt="file", site="https://site.test"),
    dict(id="c3", set="mixedobj", default="en", pdl=False, base="/base", ts="always", fmt="preserve", site=""),
    dict(id="c4", set="paths", default="en", pdl=True, base="/", ts="always", fmt="directory", site="https://site.test",
         domains={"fr": "https://fr.example.test", "es": "https://es.example.test"}),
    dict(id="c5", set="underscore", default="chinese", pdl=False, base="/app", ts="ignore", fmt="file", site="https://site.test"),
]

PATH_CASES = ["/en/about", "/en/about.html", "/spanish/x", "/es/x", "/EN/x", "/fr_CA/deep", "/fr-ca", "/FR", "/pt-BR.html",
              "/chinese/zh-hant", "/none/", "/"]
LIST_PATHS = ["about", "/about", "", "deep/nested/", "/a/b.html"]
NORM_INPUTS = ["it_VT", "es_AR", "PT_br", "EN", "zh_Hant_TW", "de-DE", "a_B_c__d", "", "FR_ca"]
STANDALONE_LOCALES = ["en", {"path": "spanish", "codes": ["es", "es-AR"]}, "fr", {"path": "portuguese", "codes": ["pt-BR", "pt"]}]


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


def blood_cfg(c):
    base_b = '""' if c["base"] == "/" else blood_q(c["base"])
    doms = []
    for loc, origin in (c.get("domains") or {}).items():
        doms.append('bloodstro.rt.i18n.Domain { locale: %s, origin: %s }' % (blood_q(loc), blood_q(origin)))
    return ("bloodstro.rt.i18n.I18n { default_locale: %s, locales: %s, prefix_default_locale: %s, domains: [%s], "
            "base: %s, trailing_slash: %s, format: %s }" % (
                blood_q(c["default"]), blood_locales(LOCALE_SETS[c["set"]]),
                "true" if c["pdl"] else "false", ", ".join(doms), base_b, blood_q(c["ts"]), blood_q(c["fmt"])))


BLOOD_HELP = """
fn qs(s: str) -> str { bloodstro.rt.json_str(s) }

fn cat2(a: str, b: str) -> str { let out = a.clone(); out.push(b); out }

fn jbool(b: bool) -> str {
    if b { "true" } else { "false" }
}

fn jstrs(items: Vec<str>) -> str {
    let parts: Vec<str> = []
    for s in items { parts.push(qs(s)) }
    "[${std.text.join(parts, ",")}]"
}

fn jbool_list(items: Vec<bool>) -> str {
    let parts: Vec<str> = []
    for b in items { parts.push(jbool(b)) }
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
"""


def build_blood_endpoint():
    lines = ["namespace site.api.i18n", "", BLOOD_HELP.strip(), "", "pub const prerender: bool = false", "",
             "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {"]
    lines.append("    let cfgs: Vec<bloodstro.rt.i18n.I18n> = [%s]" % ", ".join(blood_cfg(c) for c in CONFIGS))
    lines.append("    let cids = [%s]" % ", ".join(blood_q(c["id"]) for c in CONFIGS))
    lines.append("    let sites = [%s]" % ", ".join(blood_q(c["site"]) for c in CONFIGS))
    lines.append("    let rows: Vec<(str, str)> = []")
    lines.append("    for ci in 0..cids.len() {")
    lines.append("        let i = cfgs[ci].clone()")
    lines.append("        let site = sites[ci].clone()")
    lines.append("        let hp: Vec<bool> = []")
    for p in PATH_CASES:
        lines.append("        hp.push(i.path_has_locale(%s))" % blood_q(p))
    lines.append("        let rels: Vec<(str, str)> = []")
    lines.append("        let abss: Vec<(str, str)> = []")
    for p in LIST_PATHS:
        lines.append("        rels.push((%s, jstrs(i.relative_url_list(%s))))" % (blood_q(p), blood_q(p)))
        lines.append("        abss.push((%s, jstrs(i.absolute_url_list(%s, site))))" % (blood_q(p), blood_q(p)))
    lines.append("        let fields: Vec<str> = [")
    lines.append('            cat2(qs("pathHasLocale"), cat2(":", jbool_list(hp))),')
    lines.append('            cat2(qs("getRelativeLocaleUrlList"), cat2(":", jmap_list(rels))),')
    lines.append('            cat2(qs("getAbsoluteLocaleUrlList"), cat2(":", jmap_list(abss))),')
    lines.append('            cat2(qs("toCodes"), cat2(":", jstrs(bloodstro.rt.i18n.to_codes(i.locales)))),')
    lines.append('            cat2(qs("toPaths"), cat2(":", jstrs(bloodstro.rt.i18n.to_paths(i.locales)))),')
    lines.append("        ]")
    lines.append('        rows.push((cids[ci].clone(), cat2("{", cat2(std.text.join(fields, ","), "}"))))')
    lines.append("    }")
    lines.append("    let ctx_hp: Vec<bool> = []")
    for p in PATH_CASES:
        lines.append("    ctx_hp.push(ctx.path_has_locale(%s))" % blood_q(p))
    lines.append("    let ctx_rels: Vec<(str, str)> = []")
    lines.append("    let ctx_abss: Vec<(str, str)> = []")
    for p in LIST_PATHS:
        lines.append("    ctx_rels.push((%s, jstrs(ctx.locale_urls(%s))))" % (blood_q(p), blood_q(p)))
        lines.append("    ctx_abss.push((%s, jstrs(ctx.locale_absolute_urls(%s))))" % (blood_q(p), blood_q(p)))
    lines.append("    let cfields: Vec<str> = [")
    lines.append('        cat2(qs("pathHasLocale"), cat2(":", jbool_list(ctx_hp))),')
    lines.append('        cat2(qs("getRelativeLocaleUrlList"), cat2(":", jmap_list(ctx_rels))),')
    lines.append('        cat2(qs("getAbsoluteLocaleUrlList"), cat2(":", jmap_list(ctx_abss))),')
    lines.append('        cat2(qs("toCodes"), cat2(":", jstrs(ctx.locale_codes()))),')
    lines.append('        cat2(qs("toPaths"), cat2(":", jstrs(ctx.locale_paths()))),')
    lines.append("    ]")
    lines.append('    rows.push(("ctx_site", cat2("{", cat2(std.text.join(cfields, ","), "}"))))')
    lines.append("    let norm_rows: Vec<str> = []")
    for s in NORM_INPUTS:
        lines.append('    norm_rows.push(cat2(qs(%s), cat2(":", qs(bloodstro.rt.i18n.normalize_locale(%s)))))' % (blood_q(s), blood_q(s)))
    lines.append('    rows.push(("normalizeTheLocale", cat2("{", cat2(std.text.join(norm_rows, ","), "}"))))')
    lines.append("    let mixed: Vec<bloodstro.rt.i18n.Locale> = %s" % blood_locales(STANDALONE_LOCALES))
    lines.append('    rows.push(("standaloneCodes", jstrs(bloodstro.rt.i18n.to_codes(mixed))))')
    lines.append('    rows.push(("standalonePaths", jstrs(bloodstro.rt.i18n.to_paths(mixed))))')
    lines.append('    let body = jmap_list(rows)')
    lines.append('    http.Response.text(200, body)')
    lines.append("}")
    return "\n".join(lines) + "\n"


def qs_lit(s):
    return "qs(%s)" % blood_q(s)


def node_script():
    return """
import * as I from './node_modules/astro/dist/i18n/index.js';
import * as P from './node_modules/astro/dist/i18n/path.js';
import { toRoutingStrategy } from './node_modules/astro/dist/core/app/common.js';
const spec = JSON.parse(process.env.SPEC_JSON);
const out = {};
function strat(c) { return toRoutingStrategy({ prefixDefaultLocale: c.pdl }, c.domains || undefined); }
function rowFor(c, site) {
  const locales = spec.sets[c.set];
  const base = c.base === '/' ? '/' : c.base;
  const common = { base, trailingSlash: c.ts, format: c.fmt, defaultLocale: c.default, locales, strategy: strat(c), domains: c.domains };
  const row = { pathHasLocale: spec.pathCases.map(p => P.pathHasLocale(p, locales)) };
  row.getRelativeLocaleUrlList = {};
  row.getAbsoluteLocaleUrlList = {};
  for (const p of spec.listPaths) {
    row.getRelativeLocaleUrlList[p] = I.getLocaleRelativeUrlList({ ...common, path: p });
    row.getAbsoluteLocaleUrlList[p] = I.getLocaleAbsoluteUrlList({ ...common, path: p, site, isBuild: true });
  }
  row.toCodes = I.toCodes(locales);
  row.toPaths = I.toPaths(locales);
  return row;
}
for (const c of spec.configs) out[c.id] = rowFor(c, c.site);
out.ctx_site = rowFor(spec.siteCfg, 'https://fixture.test');
out.normalizeTheLocale = {};
for (const s of spec.normInputs) out.normalizeTheLocale[s] = P.normalizeTheLocale(s);
out.standaloneCodes = I.toCodes(spec.standalone);
out.standalonePaths = I.toPaths(spec.standalone);
console.log(JSON.stringify(out));
"""


def oracle():
    spec = dict(configs=CONFIGS, sets=LOCALE_SETS, pathCases=PATH_CASES, listPaths=LIST_PATHS,
                siteCfg=CONFIGS[1], normInputs=NORM_INPUTS, standalone=STANDALONE_LOCALES)
    env = dict(ENV, SPEC_JSON=json.dumps(spec))
    r = subprocess.run(["node", "--input-type=module", "-e", node_script()], cwd=ASTRO_DIR, env=env,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("node oracle failed: " + r.stderr[-500:])
    return json.loads(r.stdout)


def suites():
    c1 = CONFIGS[1]
    site_i18n = ("        i18n: bloodstro.rt.i18n.I18n {\n"
                 "            default_locale: %s\n"
                 "            locales: %s\n"
                 "            prefix_default_locale: true\n"
                 "        }\n"
                 "        base: \"/docs\"\n"
                 "        trailing_slash: .Always\n" % (blood_q(c1["default"]), blood_locales(LOCALE_SETS[c1["set"]])))
    s = Site("rt-r6-i18n", {"src/pages/api/i18n.blood": build_blood_endpoint()}, output="server", config_extra=site_i18n)
    su = Suite(s, "rt_r6_i18n", "extras/src/i18n.blood to_codes/to_paths/absolute_url_build, rt/src/ctx.blood")

    cache = {}

    def results(s):
        if "b" not in cache:
            r = s.req("/docs/api/i18n")
            cache["b"] = json.loads(r.text) if r.status == 200 else {"_err": r.status, "_body": r.text[:300]}
        if "a" not in cache:
            cache["a"] = oracle()
        return cache["b"], cache["a"]

    for name in ["pathHasLocale", "getRelativeLocaleUrlList", "getAbsoluteLocaleUrlList", "toCodes", "toPaths"]:
        def make(n):
            def f(s):
                b, a = results(s)
                if "_err" in b:
                    return False, repr(b)
                diffs = []
                ids = [c["id"] for c in CONFIGS] + ["ctx_site"]
                for cid in ids:
                    if b[cid][n] != a[cid][n]:
                        diffs.append({cid: {"blood": b[cid][n], "astro": a[cid][n]}})
                return (not diffs), (json.dumps(diffs, ensure_ascii=False)[:800] if diffs else "all %d configs equal" % len(ids))
            return f
        su.t("%s matches astro:i18n across %d configs + live Ctx" % (name, len(CONFIGS)), REF, "deep equal on every config",
             make(name))

    def norm_check(s):
        b, a = results(s)
        if "_err" in b:
            return False, repr(b)
        return b["normalizeTheLocale"] == a["normalizeTheLocale"], "blood=%r astro=%r" % (b["normalizeTheLocale"], a["normalizeTheLocale"])
    su.t("normalizeTheLocale matches astro:i18n on _/-, case and empty inputs", REF, "deep equal", norm_check)

    def codes_paths_extra(s):
        b, a = results(s)
        if "_err" in b:
            return False, repr(b)
        ok = b["standaloneCodes"] == a["standaloneCodes"] and b["standalonePaths"] == a["standalonePaths"]
        return ok, "codes equal=%s paths equal=%s" % (b["standaloneCodes"] == a["standaloneCodes"], b["standalonePaths"] == a["standalonePaths"])
    su.t("toCodes and toPaths on mixed string/object locale arrays match astro:i18n", REF, "deep equal", codes_paths_extra)
    return [su]
