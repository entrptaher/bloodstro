"""rt: i18n.domains, i18n.routing 'manual' and astro:i18n middleware(), diffed against live Astro 7.5.3 (@astrojs/node)
servers with the same config plus executable Node oracles of astro's i18n routing/domain/error functions."""
import json, os, re, shutil, subprocess
from lib import *
from _twin import AstroServer

AREA = "rt_r6_i18n_routing"
DOC = "docs.astro.build/en/guides/internationalization/"
DOC_API = "docs.astro.build/en/reference/modules/astro-i18n/"

PAGES = ["index", "about", "en/index", "en/about", "fr/index", "fr/about", "de/index", "de/about"]
LOCALES_A = "['en', 'fr', 'de']"
LOCALES_B = "[bloodstro.rt.i18n.Locale { path: \"en\", codes: [\"en\"] }, bloodstro.rt.i18n.Locale { path: \"fr\", codes: [\"fr\"] }, bloodstro.rt.i18n.Locale { path: \"de\", codes: [\"de\"] }]"
DOMS_A = "{ fr: 'http://fr.example.test', de: 'http://de.example.test' }"
DOMS_B = "[bloodstro.rt.i18n.Domain { locale: \"fr\", origin: \"http://fr.example.test\" }, bloodstro.rt.i18n.Domain { locale: \"de\", origin: \"http://de.example.test\" }]"

PATHS_STD = ["/", "/about", "/fr", "/fr/about", "/en", "/en/about", "/de/about"]
HOSTS_DOM = ["127.0.0.1", "fr.example.test", "de.example.test", "fr.example.test:9999", "unknown.example.test"]


def i18n_blood(default="en", domains=False, prefix=False, redir=True, manual=False):
    lines = [
        "bloodstro.rt.i18n.I18n {",
        '    default_locale: "%s"' % default,
        "    locales: %s" % LOCALES_B,
    ]
    if prefix:
        lines.append("    prefix_default_locale: true")
    if not redir:
        lines.append("    redirect_to_default_locale: false")
    if domains:
        lines.append("    domains: %s" % DOMS_B)
    if manual:
        lines.append("    routing_manual: true")
    lines.append("}")
    return "\n".join(lines)


def mw_blood(opts_blood):
    return (
        "namespace site.middleware\n\n"
        "pub fn on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {\n"
        "    bloodstro.rt.i18nmw.middleware(bloodstro.rt.i18nmw.Options { %s }, mut ctx, next)\n"
        "}\n"
    ) % opts_blood


def mw_astro(opts_js):
    return "import { middleware } from 'astro:i18n';\nexport const onRequest = middleware(%s);\n" % opts_js


CUSTOM_MW_A = "export const onRequest = async (ctx, next) => { const r = await next(); r.headers.set('x-mw', 'custom'); return r; };\n"
CUSTOM_MW_B = (
    "namespace site.middleware\n\n"
    "pub fn on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {\n"
    "    let r = next(mut ctx)\n"
    "    r.with_added_header(\"X-Mw\", \"custom\")\n"
    "}\n"
)

SPECS = [
    dict(name="dom_always", suite=0,
         astro_i18n="{ defaultLocale: 'en', locales: %s, domains: %s, routing: { prefixDefaultLocale: true, redirectToDefaultLocale: true } }" % (LOCALES_A, DOMS_A),
         blood_i18n=i18n_blood(domains=True, prefix=True, redir=True),
         hosts=HOSTS_DOM, paths=PATHS_STD,
         label="domains + prefixDefaultLocale:true + redirectToDefaultLocale:true (domain Host mapping, no prefix-redirect on URL)"),
    dict(name="dom_noredir", suite=0,
         astro_i18n="{ defaultLocale: 'en', locales: %s, domains: %s, routing: { prefixDefaultLocale: true, redirectToDefaultLocale: false } }" % (LOCALES_A, DOMS_A),
         blood_i18n=i18n_blood(domains=True, prefix=True, redir=False),
         hosts=HOSTS_DOM, paths=PATHS_STD,
         label="domains + prefixDefaultLocale:true + redirectToDefaultLocale:false (domains-prefix-always-no-redirect)"),
    dict(name="manual_invalid", suite=0,
         astro_i18n="{ defaultLocale: 'en', locales: %s, routing: 'manual' }" % LOCALES_A,
         blood_i18n=i18n_blood(manual=True),
         astro_mw=mw_astro("{ prefixDefaultLocale: false, redirectToDefaultLocale: true }"),
         blood_mw=mw_blood("prefix_default_locale: false, redirect_to_default_locale: true"),
         hosts=["127.0.0.1"], paths=["/", "/about", "/fr"],
         label="manual middleware({prefixDefaultLocale:false, redirectToDefaultLocale:true}) throws InvalidI18nMiddlewareConfiguration (500)"),
    dict(name="dom_other", suite=1,
         astro_i18n="{ defaultLocale: 'en', locales: %s, domains: %s, routing: { prefixDefaultLocale: false } }" % (LOCALES_A, DOMS_A),
         blood_i18n=i18n_blood(domains=True, prefix=False),
         hosts=HOSTS_DOM, paths=PATHS_STD,
         label="domains + prefixDefaultLocale:false (domains-prefix-other-locales)"),
    dict(name="manual_custom", suite=1,
         astro_i18n="{ defaultLocale: 'en', locales: %s, routing: 'manual' }" % LOCALES_A,
         blood_i18n=i18n_blood(manual=True),
         astro_mw=CUSTOM_MW_A, blood_mw=CUSTOM_MW_B,
         hosts=["127.0.0.1"], paths=PATHS_STD + ["/api/ep"], extra_header="x-mw",
         label="routing:'manual' with custom non-i18n middleware disables automatic i18n redirects/404s"),
    dict(name="wrong_strategy", suite=1,
         astro_i18n="{ defaultLocale: 'en', locales: %s, routing: { prefixDefaultLocale: false } }" % LOCALES_A,
         blood_i18n=i18n_blood(prefix=False),
         astro_mw=mw_astro("{ prefixDefaultLocale: true }"),
         blood_mw=mw_blood("prefix_default_locale: true"),
         hosts=["127.0.0.1"], paths=["/", "/about", "/fr"],
         label="astro:i18n middleware() on non-manual routing throws IncorrectStrategyForI18n (500)"),
    dict(name="manual_mw_always", suite=2,
         astro_i18n="{ defaultLocale: 'en', locales: %s, routing: 'manual' }" % LOCALES_A,
         blood_i18n=i18n_blood(manual=True),
         astro_mw=mw_astro("{ prefixDefaultLocale: true, redirectToDefaultLocale: true }"),
         blood_mw=mw_blood("prefix_default_locale: true, redirect_to_default_locale: true"),
         hosts=["127.0.0.1"], paths=PATHS_STD + ["/api/ep"],
         label="routing:'manual' + middleware({prefixDefaultLocale:true, redirectToDefaultLocale:true})"),
    dict(name="manual_mw_noredir", suite=2,
         astro_i18n="{ defaultLocale: 'en', locales: %s, routing: 'manual' }" % LOCALES_A,
         blood_i18n=i18n_blood(manual=True),
         astro_mw=mw_astro("{ prefixDefaultLocale: true, redirectToDefaultLocale: false }"),
         blood_mw=mw_blood("prefix_default_locale: true, redirect_to_default_locale: false"),
         hosts=["127.0.0.1"], paths=PATHS_STD + ["/api/ep"],
         label="routing:'manual' + middleware({prefixDefaultLocale:true, redirectToDefaultLocale:false})"),
    dict(name="manual_mw_other", suite=3,
         astro_i18n="{ defaultLocale: 'en', locales: %s, routing: 'manual' }" % LOCALES_A,
         blood_i18n=i18n_blood(manual=True),
         astro_mw=mw_astro("{ prefixDefaultLocale: false }"),
         blood_mw=mw_blood("prefix_default_locale: false"),
         hosts=["127.0.0.1"], paths=PATHS_STD + ["/api/ep"],
         label="routing:'manual' + middleware({prefixDefaultLocale:false}) (default-locale prefix 404 + Location)"),
    dict(name="manual_mw_prefixonly", suite=3, with_oracle=True,
         astro_i18n="{ defaultLocale: 'en', locales: %s, routing: 'manual' }" % LOCALES_A,
         blood_i18n=i18n_blood(manual=True),
         astro_mw=mw_astro("{ prefixDefaultLocale: true }"),
         blood_mw=mw_blood("prefix_default_locale: true"),
         hosts=["127.0.0.1"], paths=PATHS_STD + ["/api/ep"],
         label="routing:'manual' + middleware({prefixDefaultLocale:true}) (omitted redirectToDefaultLocale is falsy)"),
]


def bq(s):
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"': out.append('\\"')
        elif ch == '\\': out.append('\\\\')
        elif ch == '\n': out.append('\\n')
        elif ch == '\r': out.append('\\r')
        elif ch == '\t': out.append('\\t')
        elif o < 0x20 or o == 0x7f: out.append('\\u{%x}' % o)
        else: out.append(ch)
    out.append('"')
    return ''.join(out)


def oracle_cases():
    strat_routes = [
        ("manual", "manual"),
        ({"prefixDefaultLocale": True, "redirectToDefaultLocale": True}, None),
        ({"prefixDefaultLocale": True, "redirectToDefaultLocale": False}, None),
        ({"prefixDefaultLocale": False, "redirectToDefaultLocale": True}, None),
        ({"prefixDefaultLocale": False}, None),
        ({}, None),
    ]
    strategies = []
    for r, _ in strat_routes:
        for has_d in (False, True):
            strategies.append(r)
    mw_strats = [
        dict(prefixDefaultLocale=p, redirectToDefaultLocale=r)
        for p in (True, False) for r in (True, False)
    ]
    doms = []
    hosts = ["fr.example.test", "fr.example.test:9999", "FR.example.test", "de.example.test", "unknown.example.test", "user@fr.example.test"]
    for strategy in ["domains-prefix-always", "domains-prefix-other-locales", "domains-prefix-always-no-redirect", "manual", "pathname-prefix-always"]:
        for base in ["", "/docs"]:
            for ts in ["ignore", "always", "never"]:
                for host in hosts:
                    for path in (["/", "/about", "/about/"] if not base else ["/docs", "/docs/", "/docs/about", "/docs/about/"]):
                        doms.append(dict(strategy=strategy, base=base, trailingSlash=ts, host=host, path=path, protocol="http"))
    return dict(strategies=strategies, mwStrategies=mw_strats, domains=doms)


NODE_ORACLE = r'''
import fs from 'node:fs';
import { toRoutingStrategy } from './node_modules/astro/dist/core/app/common.js';
import { computePathnameFromDomain } from './node_modules/astro/dist/core/i18n/domain.js';
import { InvalidI18nMiddlewareConfiguration, IncorrectStrategyForI18n } from './node_modules/@astrojs/runtime/dist/internal/core/errors/errors-data.js';

const spec = JSON.parse(process.env.SPEC_JSON);
const out = {};
const domObj = { fr: 'http://fr.example.test', de: 'http://de.example.test' };
const dl = { 'http://fr.example.test': 'fr', 'http://de.example.test': 'de' };
out.strategies = spec.strategies.map((r, i) => {
  const hasD = i % 2 === 1;
  return toRoutingStrategy(r, hasD ? domObj : undefined);
});
out.mwStrategies = spec.mwStrategies.map(o => toRoutingStrategy(o, {}));
const log = { error() {} };
out.domains = spec.domains.map(d => {
  const u = d.protocol + '://127.0.0.1' + d.path;
  const req = new Request(u, { headers: { Host: d.host } });
  return computePathnameFromDomain(req, new URL(u), { strategy: d.strategy, domainLookupTable: dl }, d.base, d.trailingSlash, [], log) ?? '';
});
out.invalidErr = [InvalidI18nMiddlewareConfiguration.name, InvalidI18nMiddlewareConfiguration.message].join('|');
out.strategyErr = [IncorrectStrategyForI18n.name, IncorrectStrategyForI18n.message('middleware')].join('|');
fs.writeFileSync(process.env.OUT_JSON, JSON.stringify(out));
'''


def oracle_blood_endpoint(spec):
    L = [
        "namespace site.api.pure",
        "",
        "pub const prerender: bool = false",
        "",
        "fn doms_cfg() -> Vec<bloodstro.rt.i18n.Domain> {",
        "    [" + ", ".join(
            "bloodstro.rt.i18n.Domain { locale: %s, origin: %s }" % (bq(loc), bq(orig))
            for loc, orig in [("fr", "http://fr.example.test"), ("de", "http://de.example.test")]
        ) + "]",
        "}",
        "",
        "fn locales_cfg() -> Vec<bloodstro.rt.i18n.Locale> {",
        "    [bloodstro.rt.i18n.Locale { path: \"en\", codes: [\"en\"] }, bloodstro.rt.i18n.Locale { path: \"fr\", codes: [\"fr\"] }, bloodstro.rt.i18n.Locale { path: \"de\", codes: [\"de\"] }]",
        "}",
        "",
        "fn part_main() -> Vec<str> {",
        "    let out: Vec<str> = []",
    ]
    for i, r in enumerate(spec["strategies"]):
        L.append("    let s%d = %s" % (i, i18n_pure_lit(r, i % 2 == 1)))
        L.append('    out.push("s%d=${s%d.strategy()}")' % (i, i))
    for i, o in enumerate(spec["mwStrategies"]):
        L.append('    out.push("m%d=${bloodstro.rt.i18nmw.strategy_for(bloodstro.rt.i18nmw.Options { prefix_default_locale: %s, redirect_to_default_locale: %s })}")' % (
            i, "true" if o["prefixDefaultLocale"] else "false", "true" if o["redirectToDefaultLocale"] else "false"))
    L.append("    let e1 = bloodstro.rt.i18nmw.config_error(bloodstro.rt.i18n.I18n { default_locale: \"en\", locales: locales_cfg(), routing_manual: true }, bloodstro.rt.i18nmw.Options { prefix_default_locale: false, redirect_to_default_locale: true }).unwrap_or(bloodstro.rt.i18nmw.ConfigError { name: \"\", message: \"\" })")
    L.append('    out.push("e1=${e1.name}|${e1.message}")')
    L.append("    let e2 = bloodstro.rt.i18nmw.config_error(bloodstro.rt.i18n.I18n { default_locale: \"en\", locales: locales_cfg() }, bloodstro.rt.i18nmw.Options { prefix_default_locale: true }).unwrap_or(bloodstro.rt.i18nmw.ConfigError { name: \"\", message: \"\" })")
    L.append('    out.push("e2=${e2.name}|${e2.message}")')
    L.append("    out")
    L.append("}")
    L.append("")

    doms = spec["domains"]
    chunk_names = []
    for start in range(0, len(doms), 40):
        chunk = doms[start:start + 40]
        name = "part_d%d" % start
        chunk_names.append(name)
        L.append("fn %s() -> Vec<str> {" % name)
        L.append("    let out: Vec<str> = []")
        for off, d in enumerate(chunk):
            i = start + off
            L.append(domain_i18n_decl(i, d))
            L.append('    let v%d = d%d.domain_pathname(%s, %s, %s)' % (i, i, bq(d["host"]), bq(d["protocol"]), bq(d["path"])))
            L.append('    out.push("d%d=${v%d}")' % (i, i))
        L.append("    out")
        L.append("}")
        L.append("")

    L.append("pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {")
    L.append("    let out = part_main()")
    for name in chunk_names:
        L.append("    for s in %s() { out.push(s.clone()) }" % name)
    L.append('    http.Response.text(200, std.text.join(out, "\\n"))')
    L.append("}")
    return "\n".join(L) + "\n"


def i18n_pure_lit(r, has_d):
    if r == "manual":
        return 'bloodstro.rt.i18n.I18n { default_locale: "en", locales: locales_cfg(), routing_manual: true }'
    fields = [
        'default_locale: "en"',
        "locales: locales_cfg()",
        "prefix_default_locale: %s" % ("true" if r.get("prefixDefaultLocale", False) else "false"),
        "redirect_to_default_locale: %s" % ("true" if r.get("redirectToDefaultLocale", False) else "false"),
    ]
    if has_d:
        fields.append("domains: doms_cfg()")
    return "bloodstro.rt.i18n.I18n { %s }" % ", ".join(fields)


def domain_i18n_decl(i, d):
    s = d["strategy"]
    prefix = s in ("domains-prefix-always", "domains-prefix-always-no-redirect", "pathname-prefix-always")
    redir = s != "domains-prefix-always-no-redirect"
    fields = [
        'default_locale: "en"',
        "locales: locales_cfg()",
        "prefix_default_locale: %s" % ("true" if prefix else "false"),
        "redirect_to_default_locale: %s" % ("true" if redir else "false"),
        "base: %s" % bq(d["base"]),
        "trailing_slash: %s" % bq(d["trailingSlash"]),
    ]
    if not s.startswith("pathname-") and s != "manual":
        fields.append("domains: doms_cfg()")
    if s == "manual":
        fields.append("routing_manual: true")
    return "    let d%d = bloodstro.rt.i18n.I18n { %s }" % (i, ", ".join(fields))


def blood_ep():
    return ("namespace site.api.ep\n\npub const prerender: bool = false\n\n"
            "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
            "    http.Response.text(200, \"EP\")\n}\n")


def astro_ep():
    return "export const prerender = false;\nexport const GET = () => new Response('EP');\n"


def astro_page(pid):
    return "---\nexport const prerender = false;\n---\n<p id=\"m\">%s|{Astro.currentLocale}</p>\n" % pid


def blood_page(pid):
    return "---\nexport prerender = false\n---\n<p id=\"m\">%s|{ctx.current_locale()}</p>\n" % pid


def outcome(r, extra_header=None):
    m = re.search(r'<p id="m">([^<]*)</p>', r.text)
    loc = r.h("location")
    body_part = m.group(1) if m else (("b:" + r.text) if r.status == 200 else ("bodylen:%d" % len(r.text) if r.status == 500 else "-"))
    s = "%d %s %s" % (r.status, loc or "-", body_part)
    if extra_header:
        s += " hdr=" + (r.h(extra_header) or "-")
    return s


class HostSite(Site):
    """Site whose preview server accepts arbitrary Host headers (like `node dist/server/entry.mjs`)."""
    def start(self):
        if not self.build_ok:
            return False
        args = [BIN, self.mode, "--port", str(self.port), "--allowed-hosts", "true"]
        self.logf = open(os.path.join(self.dir, "server.log"), "w")
        self.proc = subprocess.Popen(args, cwd=self.dir, env=ENV, stdout=self.logf, stderr=subprocess.STDOUT,
                                     start_new_session=True)
        import socket as _sock, time as _time
        for _ in range(200):
            try:
                _sock.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return True
            except OSError:
                _time.sleep(0.1)
        return False


class CfgSuite:
    def __init__(self, idx, specs):
        self.idx = idx
        self.specs = specs
        self.port = fixed_port(AREA, idx)
        self.site = Site("rt-r6-i18n-suite%d" % idx, {"src/pages/unused.bstro": blood_page("unused")}, output="server")

    def run_one(self, sp):
        name = sp["name"]
        a_files = {"src/pages/%s.astro" % p: astro_page(p) for p in PAGES}
        a_files["src/pages/api/ep.ts"] = astro_ep()
        if sp.get("astro_mw"):
            a_files["src/middleware.mjs"] = sp["astro_mw"]
        b_files = {"src/pages/%s.bstro" % p: blood_page(p) for p in PAGES}
        b_files["src/pages/api/ep.blood"] = blood_ep()
        if sp.get("blood_mw"):
            b_files["src/middleware.blood"] = sp["blood_mw"]
        if sp.get("with_oracle"):
            spec = oracle_cases()
            b_files["src/pages/api/pure.blood"] = oracle_blood_endpoint(spec)

        astro_cfg = ("import node from '@astrojs/node';\nexport default { site: 'https://fixture.test', output: 'server', "
                     "adapter: node({ mode: 'standalone' }), devToolbar: { enabled: false }, i18n: %s };\n") % sp["astro_i18n"]
        a = AstroServer("rt-r6-i18n-" + name, a_files, self.port, config=astro_cfg)
        b = HostSite("rt-r6-i18n-" + name, b_files, output="server", config_extra="        i18n: " + sp["blood_i18n"].replace("\n", "\n        "))
        doc = DOC_API if "middleware" in sp["label"] else DOC
        ref = "live Astro 7.5.3 (@astrojs/node) with identical i18n config"
        sname = "[%s] %s" % (name, sp["label"])
        a_ok = a.build() and a.start()
        b_built = b.build()
        b_up = b_built and b.start()
        try:
            if not (a_ok and b_up):
                record(AREA, sname, ref, "same responses as live Astro", False,
                       "astro ok=%s log=%s | blood built=%s started=%s build_log=%s" % (
                           a_ok, tail(a.log, 300), b_built, b_up, tail(b.build_log or b.start_error, 400)),
                       "rt/src/gate.blood, rt/src/i18n_mw.blood")
                return
            outs_o, outs_t = [], []
            for host in sp["hosts"]:
                for p in sp["paths"]:
                    o = outcome(b.req(p, headers={"Host": host}), sp.get("extra_header"))
                    t = outcome(a.req(p, headers={"Host": host}), sp.get("extra_header"))
                    label = "%s%s" % (host + " " if host != "127.0.0.1" else "", p)
                    outs_o.append((label, o))
                    outs_t.append((label, t))
            diffs = [(lbl, vo, vt) for (lbl, vo), (_, vt) in zip(outs_o, outs_t) if vo != vt]
            if len(outs_o) != len(outs_t):
                diffs.append(("count", len(outs_o), len(outs_t)))
            record(AREA, sname, ref, "identical (status, Location, marker/body, extra header) across %d requests" % len(outs_t),
                   not diffs and len(outs_o) == len(outs_t),
                   "equal: %r" % outs_t[:3] if not diffs else "diffs (case, ours, astro): %r" % diffs[:6],
                   "fixture %s vs %s" % (b.dir, a.dir), "rt/src/gate.blood, rt/src/i18n_mw.blood")

            if sp.get("with_oracle"):
                spec = oracle_cases()
                env = dict(ENV, SPEC_JSON=json.dumps(spec))
                node_out = os.path.join(TMP, "rt-r6-i18n-node-oracle.json")
                env["OUT_JSON"] = node_out
                if os.path.exists(node_out):
                    os.unlink(node_out)
                script_path = os.path.join(TMP, "rt-r6-i18n-oracle.mjs")
                open(script_path, "w").write(NODE_ORACLE.replace("./node_modules", ASTRO_DIR + "/node_modules"))
                r = subprocess.run(["node", script_path], cwd=ASTRO_DIR, env=env, capture_output=True, text=True, timeout=120)
                if r.returncode != 0:
                    record(AREA, "[oracle] toRoutingStrategy / computePathnameFromDomain / i18n error data vs Node oracle",
                           "astro/dist/core/app/common.js, astro/dist/core/i18n/domain.js, errors-data.js", "node exits 0", False, r.stderr[-800:])
                    return
                theirs_j = json.loads(open(node_out).read())
                ours_txt = b.req("/api/pure", headers={"Host": "127.0.0.1"}).text
                ours_map = {}
                for line in ours_txt.split("\n"):
                    if "=" in line:
                        k, v = line.split("=", 1)
                        ours_map[k] = v
                exp_map = {}
                for i, v in enumerate(theirs_j["strategies"]):
                    exp_map["s%d" % i] = v
                for i, v in enumerate(theirs_j["mwStrategies"]):
                    exp_map["m%d" % i] = v
                for i, v in enumerate(theirs_j["domains"]):
                    exp_map["d%d" % i] = v
                exp_map["e1"] = theirs_j["invalidErr"]
                exp_map["e2"] = theirs_j["strategyErr"]
                bad = [(k, ours_map.get(k), v) for k, v in exp_map.items() if ours_map.get(k) != v]
                extra = sorted(set(ours_map) - set(exp_map))
                record(AREA, "[oracle] toRoutingStrategy / strategy_for / computePathnameFromDomain / middleware() error data",
                       "Node oracle importing astro/dist/core/app/common.js, astro/dist/core/i18n/domain.js and errors-data.js",
                       "all %d values identical" % len(exp_map), not bad and not extra and len(ours_map) == len(exp_map),
                       "all %d values match" % len(exp_map) if not bad and not extra else "diffs (key, ours, astro): %r extra=%r" % (bad[:8], extra[:5]),
                       "", "rt/src/x_i18n.blood domain_pathname, rt/src/i18n_mw.blood")
        finally:
            b.stop()
            a.stop()

    def run(self):
        for sp in self.specs:
            try:
                self.run_one(sp)
            except Exception as e:
                record(AREA, "[%s] exception" % sp["name"], DOC, "no exception", False, repr(e))


def suites():
    groups = {}
    for sp in SPECS:
        groups.setdefault(sp["suite"], []).append(sp)
    return [CfgSuite(idx, groups[idx]) for idx in sorted(groups)]
