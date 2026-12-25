"""U17 (round 6): integration API `setAdapter` + `adapterFeatures` / `supportedAstroFeatures`, `addRenderer`,
`createCodegenDir`, `refreshContent`, and `normalizeCodegenDir` / `resolveMiddlewareMode`.

Compared against real Astro 7.5.3: its own `runHookConfigSetup`, `runHookConfigDone` (`setAdapter` runs
`validateSetAdapter`, `validateSupportedFeatures`, `settings.buildOutput` update), `runHookServerSetup`
(`refreshContent`), `resolveMiddlewareMode` and `normalizeCodegenDir` imported from `astro/dist/...`, plus real
`astro build` twins for end-to-end integration builds. Pure API cases run in one Blood driver binary linked against
`bloodstro.islands` (`IntegrationApi`).
"""
import json, os, shutil, subprocess, types

from lib import *

AREA = "build_r6_hooks"
SUSPECT = "islands/src/integration.blood (set_adapter, add_renderer, create_codegen_dir, refresh_content), cli/src/integrations.blood (runner, protocol)"
BSRUN = os.environ.get("BSRUN") or "/data/workspace/dev/_work/bin/bsrun"
CAPS = "[.Clock, .Fs, .Net, .Process, .Random, .Scheduler]"
NS_MAP = [
    ("staticOutput", "static_output"), ("hybridOutput", "hybrid_output"), ("serverOutput", "server_output"),
    ("i18nDomains", "i18n_domains"), ("envGetSecret", "env_get_secret"), ("sharpImageService", "sharp_image_service"),
]
STABLE_ALL = {k: "stable" for k, _ in NS_MAP}


def bq(s):
    return json.dumps(s)


def blood_spec(s):
    p = ["name: " + bq(s["name"])]
    f = s.get("features", {})
    fp = []
    for jk, bk, kind in [
        ("buildOutput", "build_output", "s"), ("middlewareMode", "middleware_mode", "s"),
        ("edgeMiddleware", "edge_middleware", "b"), ("staticHeaders", "static_headers", "b"),
        ("preserveBuildClientDir", "preserve_build_client_dir", "b"), ("preserveBuildServerDir", "preserve_build_server_dir", "b"),
    ]:
        if jk in f:
            v = bq(f[jk]) if kind == "s" else ("true" if f[jk] else "false")
            fp.append("%s: %s" % (bk, v))
    if fp:
        p.append("features: bloodstro.islands.AdapterFeatures { %s }" % ", ".join(fp))
    if s.get("hasFeatureMap", True) is False:
        p.append("has_feature_map: false")
    for jk, bk in NS_MAP:
        if jk in s.get("supported", {}):
            sv = s["supported"][jk]
            so, sm, ss = (sv, "", "") if isinstance(sv, str) else (sv.get("support", "unsupported"), sv.get("message", ""), sv.get("suppress", ""))
            p.append('%s: bloodstro.islands.FeatureSupport { support: %s, message: %s, suppress: %s }' % (bk, bq(so), bq(sm), bq(ss)))
    p.append("entrypoint_resolution: " + bq(s.get("entrypointResolution", "")))
    return "bloodstro.islands.AdapterSpec { %s }" % ", ".join(p)


BASE_URL = "https://site.test"


def sa_case(cid, adapters, cfg_out="static", build_out=None, command="build", site=BASE_URL, pre_adapter="", i18n_domains=False, env_schema=False, sharp_image=False):
    if isinstance(adapters, dict):
        adapters = [adapters]
    for a in adapters:
        a.setdefault("entrypointResolution", "auto")
        a.setdefault("supported", {})
    if build_out is None:
        build_out = "server" if cfg_out == "server" else "static"
    return dict(kind="setAdapter", id=cid, adapters=adapters, cfgOut=cfg_out, buildOut=build_out, command=command,
                site=site, preAdapter=pre_adapter, i18nDomains=i18n_domains, envSchema=env_schema, sharpImage=sharp_image)


FEATURE_MAP_CASES = [
    sa_case("static-buildoutput-kept", dict(name="static-ad", features={"buildOutput": "static"}, supported=STABLE_ALL, entrypointResolution="auto")),
    sa_case("server-buildoutput-flips", dict(name="srv-ad", features={"buildOutput": "server"}, supported=STABLE_ALL)),
    sa_case("default-features-unset-buildoutput", dict(name="srv-default", supported={k: "stable" for k in ("hybridOutput", "serverOutput", "sharpImageService")}, features={"buildOutput": "server"})),
    sa_case("missing-feature-map", dict(name="nofm", hasFeatureMap=False, features={"buildOutput": "static"})),
    sa_case("missing-feature-map-after-ep-warn", dict(name="nofm2", hasFeatureMap=False, entrypointResolution="")),
    sa_case("entrypoint-resolution-undefined", dict(name="exp-default", supported={"staticOutput": "stable"}, features={"buildOutput": "static"})),
    sa_case("entrypoint-resolution-explicit-string", dict(name="exp-str", entrypointResolution="explicit", supported={"staticOutput": "stable"}, features={"buildOutput": "static"})),
    sa_case("entrypoint-resolution-auto", dict(name="auto-ep", entrypointResolution="auto", supported={"staticOutput": "stable"}, features={"buildOutput": "static"})),
    sa_case("pre-existing-same-adapter-no-conflict", dict(name="same-ad", supported={"staticOutput": "stable"}, features={"buildOutput": "static"}), pre_adapter="same-ad"),
    sa_case("conflict-two-setadapter-calls", [dict(name="one", supported={"staticOutput": "stable"}, entrypointResolution="auto"), dict(name="two", supported={"staticOutput": "stable"})]),
    sa_case("pre-existing-other-adapter-conflict", dict(name="two", supported={"staticOutput": "stable"}), pre_adapter="one"),
    sa_case("mismatch-static-adapter-server-config-build", dict(name="my-static-ad", features={"buildOutput": "static"}), cfg_out="server", command="build"),
    sa_case("mismatch-vercel-static-hint", dict(name="@astrojs/vercel/static", features={"buildOutput": "static"}), cfg_out="server", command="build"),
    sa_case("mismatch-static-adapter-server-config-dev", dict(name="my-static-ad", features={"buildOutput": "static"}, supported=STABLE_ALL), cfg_out="server", command="dev"),
    sa_case("support-kinds-all-levels", dict(name="kinds", features={"buildOutput": "server"}, entrypointResolution="auto", supported={
        "serverOutput": "deprecated", "hybridOutput": "limited", "envGetSecret": "experimental", "sharpImageService": "stable"}), cfg_out="server", env_schema=True, sharp_image=True),
    sa_case("support-kinds-not-triggered-when-config-inactive", dict(name="quiet", features={"buildOutput": "static"}, entrypointResolution="auto", supported={
        "staticOutput": "limited", "i18nDomains": "unsupported", "envGetSecret": "unsupported", "sharpImageService": "unsupported"}), cfg_out="static"),
    sa_case("i18n-domains-checked-only-with-domains", dict(name="i18n-ad", features={"buildOutput": "server"}, entrypointResolution="auto", supported={"i18nDomains": "unsupported"}), cfg_out="server", i18n_domains=True, site=""),
    sa_case("i18n-domains-skipped-without-domains-config", dict(name="i18n-skip", features={"buildOutput": "static"}, entrypointResolution="auto", supported={"i18nDomains": "unsupported"}), cfg_out="static", i18n_domains=False),
    sa_case("custom-messages-and-suppress", dict(name="msg-ad", features={"buildOutput": "server"}, entrypointResolution="auto", supported={
        "serverOutput": {"support": "experimental", "message": "custom default kept", "suppress": ""},
        "sharpImageService": {"support": "limited", "message": "custom default hidden", "suppress": "default"},
        "envGetSecret": {"support": "unsupported", "message": "custom all hidden", "suppress": "all"},
        "hybridOutput": {"support": "limited", "message": "", "suppress": ""}}), cfg_out="server", env_schema=True, sharp_image=True),
]

EXTRA_CASES = [
    dict(kind="addRenderer", id="renderers-ok-jsx-last", integ="site.integrations.r", calls=[("preact", "pkg/preact/server.mjs"), ("astro:jsx", "jsx/server.mjs"), ("solid", "pkg/solid/server.mjs")]),
    dict(kind="addRenderer", id="renderer-unnamed-error", integ="site.integrations.r", calls=[("", "x.mjs")]),
    dict(kind="addRenderer", id="renderer-no-entrypoint-error", integ="site.integrations.r", calls=[("myfw", "")]),
    dict(kind="createCodegenDir", id="codegen-dir-creates", integ="site.integrations.cg", names=["site.integrations.cg"]),
    dict(kind="normalizeCodegenDir", id="codegen-safe-chars", names=["@scope/my adapter", "plain-name_1.2", "x/y\\z q", "vue@3"]),
    dict(kind="resolveMiddlewareMode", id="middleware-modes", features=[{}, {"edgeMiddleware": True}, {"edgeMiddleware": False}, {"middlewareMode": "edge", "edgeMiddleware": True}, {"middlewareMode": "classic", "edgeMiddleware": True}, {"middlewareMode": "edge"}]),
    dict(kind="refreshContent", id="refresh-content-server-setup"),
]

ALL_CASES = FEATURE_MAP_CASES + EXTRA_CASES

NODE_SCRIPT = r"""
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { resolveConfig } from 'ASTRO_DIST/core/config/index.js';
import { runHookConfigSetup, runHookConfigDone, runHookServerSetup, normalizeCodegenDir } from 'ASTRO_DIST/integrations/hooks.js';
import { resolveMiddlewareMode } from 'ASTRO_DIST/integrations/adapter-utils.js';

const work = process.argv[2];
const cases = JSON.parse(fs.readFileSync(path.join(work, 'cases.json'), 'utf8'));
const root = path.join(work, 'astro-root');
fs.mkdirSync(root, { recursive: true });
const rootUrl = pathToFileURL(root + '/');

function mkLogger() {
  const logs = [];
  const l = {
    info: (...a) => logs.push(['info', String(a.length > 1 ? a[1] : a[0])]),
    warn: (...a) => logs.push(['warn', String(a.length > 1 ? a[1] : a[0])]),
    error: (...a) => logs.push(['error', String(a.length > 1 ? a[1] : a[0])]),
    debug: () => {},
    forkIntegrationLogger: () => l,
  };
  return { l, logs };
}

function cleanLogs(logs, err) {
  return logs.filter(([, m]) => !(err && (m.includes('An unhandled error occurred while running') || m === 'undefined' || m === 'null')));
}

function jsAdapter(s) {
  const a = { name: s.name };
  if (s.features && Object.keys(s.features).length) a.adapterFeatures = s.features;
  if (s.hasFeatureMap !== false) {
    a.supportedAstroFeatures = {};
    for (const [k, v] of Object.entries(s.supported || {})) a.supportedAstroFeatures[k] = v;
  }
  if (s.entrypointResolution) a.entrypointResolution = s.entrypointResolution;
  return a;
}

const results = {};
const baseCache = {};
async function baseConfig(output, site) {
  const key = output + '|' + site;
  if (!baseCache[key]) {
    const opts = { root: rootUrl.href, configFile: false, output };
    if (site) opts.site = site;
    baseCache[key] = (await resolveConfig(opts, 'build')).astroConfig;
  }
  return baseCache[key];
}

for (const c of cases) {
  if (c.kind === 'setAdapter') {
    const { l, logs } = mkLogger();
    const bc = await baseConfig(c.cfgOut, c.site);
    const cfg = {
      ...bc,
      output: c.cfgOut,
      site: c.site || undefined,
      integrations: c.adapters.map((s, i) => {
        const a = jsAdapter(s);
        return { name: i === 0 ? 'integ' : 'integ' + (i + 1), hooks: { 'astro:config:done': (p) => p.setAdapter(a) } };
      }),
    };
    // Integration names in conflict messages: mirror the Blood case's integration names.
    cfg.integrations = c.adapters.map((s, i) => {
      const a = jsAdapter(s);
      return { name: s._integName, hooks: { 'astro:config:done': (p) => p.setAdapter(a) } };
    });
    const i18n = c.i18nDomains ? { ...bc.i18n, domains: { en: 'https://en.example.test', fr: 'https://fr.example.test' } } : { ...bc.i18n, domains: undefined };
    cfg.i18n = i18n;
    cfg.env = { ...bc.env, schema: c.envSchema ? { SECRET_KEY: {} } : {} };
    cfg.image = { ...bc.image, service: c.sharpImage ? { entrypoint: 'astro/assets/services/sharp', config: {} } : { entrypoint: 'custom/service', config: {} } };
    const settings = {
      config: cfg,
      buildOutput: c.buildOut,
      adapter: c.preAdapter ? { name: c.preAdapter } : undefined,
      dotAstroDir: new URL('.astro/', rootUrl),
    };
    let err = null, hint = null;
    try {
      await runHookConfigDone({ settings, logger: l, command: c.command });
    } catch (e) {
      err = e && e.message ? e.message : String(e);
      hint = (e && e.hint) ? e.hint : null;
    }
    results[c.id] = { kind: c.kind, logs: cleanLogs(logs, err), err, hint, buildOutput: settings.buildOutput, adapterName: settings.adapter ? settings.adapter.name : '' };
  } else if (c.kind === 'addRenderer') {
    const { l, logs } = mkLogger();
    const bc = await baseConfig('static', '');
    const dir = path.join(work, 'cg-add', c.id);
    const settings = {
      config: { ...bc, integrations: [{ name: c.integ, hooks: { 'astro:config:setup': ({ addRenderer }) => { for (const [n, se] of c.calls) addRenderer({ name: n, serverEntrypoint: se }); } } }] },
      buildOutput: 'static', renderers: [], pageExtensions: [], middlewares: { pre: [], post: [] },
      clientDirectives: new Map(), contentEntryTypes: [], dataEntryTypes: [],
      dotAstroDir: pathToFileURL(dir + '/.astro/'),
    };
    let err = null;
    try { await runHookConfigSetup({ settings, command: 'build', logger: l }); }
    catch (e) { err = e && e.message ? e.message : String(e); }
    results[c.id] = { kind: c.kind, renderers: settings.renderers.map(r => [r.name, r.serverEntrypoint]), logs: cleanLogs(logs, err), err };
  } else if (c.kind === 'createCodegenDir') {
    const { l, logs } = mkLogger();
    const bc = await baseConfig('static', '');
    const da = path.join(work, 'cg-real-' + c.id, '.astro');
    const settings = {
      config: { ...bc, integrations: [{ name: c.integ, hooks: { 'astro:config:setup': ({ createCodegenDir }) => { globalThis.__cg = createCodegenDir(); } } }] },
      buildOutput: 'static', renderers: [], pageExtensions: [], middlewares: { pre: [], post: [] },
      clientDirectives: new Map(), contentEntryTypes: [], dataEntryTypes: [],
      dotAstroDir: pathToFileURL(da + '/'),
    };
    let err = null;
    try { await runHookConfigSetup({ settings, command: 'build', logger: l }); }
    catch (e) { err = e && e.message ? e.message : String(e); }
    const cgPath = globalThis.__cg ? globalThis.__cg.pathname : '';
    results[c.id] = { kind: c.kind, cgPath, cgRel: path.relative(da, cgPath.replace(/\/$/, '')), isDir: cgPath ? fs.statSync(cgPath).isDirectory() : false, err };
  } else if (c.kind === 'normalizeCodegenDir') {
    results[c.id] = { kind: c.kind, out: c.names.map(n => [n, normalizeCodegenDir(n)]) };
  } else if (c.kind === 'resolveMiddlewareMode') {
    results[c.id] = { kind: c.kind, out: c.features.map(f => resolveMiddlewareMode(f)) };
  } else if (c.kind === 'refreshContent') {
    const { l, logs } = mkLogger();
    let undefRet = false;
    try {
      await runHookServerSetup({
        config: { integrations: [{ name: 's', hooks: { 'astro:server:setup': async ({ refreshContent }) => { const r = await refreshContent(); undefRet = r === undefined; } } }] },
        server: {}, logger: l,
      });
    } catch (e) { logs.push(['thrown', String(e)]); }
    results[c.id] = { kind: c.kind, undefRet, logs };
  }
}
fs.writeFileSync(path.join(work, 'astro-results.json'), JSON.stringify(results));
"""


def driver_source(cases):
    lines = [
        "namespace site",
        "",
        "",
        "pub fn main() -> u8 {",
        "    provide { std.sys.Host, std.os.Libc } {",
        '        let out = ""',
    ]
    for c in cases:
        cid = c["id"]
        if c["kind"] == "setAdapter":
            lines += [
                "        let api = bloodstro.islands.IntegrationApi.new(\"config:done\")",
                f'        api.integration = "{c["integ0"]}"',
                f'        api.output = "{c["cfgOut"]}"',
                f'        api.build_output = "{c["buildOut"]}"',
                f'        api.command = "{c["command"]}"',
                f'        api.site = "{c["site"]}"',
                f'        api.adapter_name = "{c["preAdapter"]}"',
                f'        api.i18n_domains = {"true" if c["i18nDomains"] else "false"}',
                f'        api.env_schema = {"true" if c["envSchema"] else "false"}',
                f'        api.sharp_image = {"true" if c["sharpImage"] else "false"}',
            ]
            for i, a in enumerate(c["adapters"]):
                iname = a["_integName"]
                lines.append(f'        api.integration = "{iname}"')
                lines.append(f"        api.set_adapter({blood_spec(a)})")
            lines += [
                f'        out.push("=== {cid} ===\\n")',
                '        out.push("BO\\t${api.build_output}\\n")',
                '        out.push("AN\\t${api.adapter_name}\\n")',
                '        for l in api.lines { out.push("L\\t${l}\\n") }',
            ]
        elif c["kind"] == "addRenderer":
            lines += [
                "        let api = bloodstro.islands.IntegrationApi.new(\"config:setup\")",
                f'        api.integration = "{c["integ"]}"',
            ]
            for n, se in c["calls"]:
                lines.append(f"        api.add_renderer({bq(n)}, {bq(se)})")
            lines.append(f'        out.push("=== {cid} ===\\n")')
            lines.append('        for l in api.lines { out.push("L\\t${l}\\n") }')
        elif c["kind"] == "createCodegenDir":
            cg_da = c["bloodDa"]
            lines += [
                "        let api = bloodstro.islands.IntegrationApi.new(\"config:setup\")",
                f'        api.root = "{c["root"]}"',
                f'        api.integration = "{c["integ"]}"',
                f'        out.push("=== {cid} ===\\n")',
                f'        api.dot_astro = "{cg_da}"',
                '        try { let d = api.create_codegen_dir()?; out.push("CG\\t${d}\\n") } catch { _ => { out.push("CGERR\\n") } }',
            ]
        elif c["kind"] == "normalizeCodegenDir":
            lines.append(f'        out.push("=== {cid} ===\\n")')
            for n in c["names"]:
                lines.append(f'        out.push("N\\t${{bloodstro.islands.normalize_codegen_dir({bq(n)})}}\\n")')
        elif c["kind"] == "resolveMiddlewareMode":
            lines.append(f'        out.push("=== {cid} ===\\n")')
            for f in c["features"]:
                mm = f.get("middlewareMode", "")
                em = "true" if f.get("edgeMiddleware") else "false"
                lit = f"bloodstro.islands.AdapterFeatures {{ middleware_mode: {bq(mm)}, edge_middleware: {em} }}"
                lines.append(f'        out.push("M\\t${{bloodstro.islands.resolve_middleware_mode({lit})}}\\n")')
        elif c["kind"] == "refreshContent":
            lines += [
                "        let api = bloodstro.islands.IntegrationApi.new(\"server:setup\")",
                "        api.refresh_content()",
                f'        out.push("=== {cid} ===\\n")',
                '        for l in api.lines { out.push("L\\t${l}\\n") }',
            ]
    lines += [
        "        try { std.sys.Stdio.write_out(std.bytes.of_str(out))? } catch { _ => { return 1 } }",
        "        0",
        "    }",
        "}",
        "",
    ]
    return "\n".join(lines)


def unesc(s):
    out = bytearray()
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            d = s[i + 1]
            out += b"\t" if d == "t" else b"\n" if d == "n" else b"\r" if d == "r" else d.encode("utf-8")
            i += 2
        else:
            out += ch.encode("utf-8")
            i += 1
    return out.decode("utf-8")


def parse_driver(out):
    blocks = {}
    cur = None
    for line in out.splitlines():
        if line.startswith("=== ") and line.endswith(" ==="):
            cur = line[4:-4]
            blocks[cur] = []
        elif cur is not None:
            blocks[cur].append(line)
    return blocks


def build_driver(cases, work):
    ws = os.path.join(work, "drv-ws")
    shutil.rmtree(ws, ignore_errors=True)
    os.makedirs(os.path.join(ws, "site"), exist_ok=True)
    isl_src = os.path.join(os.environ["BLOODSTRO_HOME"], "islands")
    open(os.path.join(ws, "workspace.blood"), "w").write(
        'Workspace {\n    members: ["_fw/islands", "site"]\n    grants: [\n'
        '        Grant { via: ["http", "schedule"], caps: [.Clock] }\n'
        '        Grant { via: ["http", "tls"], caps: [.Fs] }\n'
        '        Grant { via: ["http", "tls.io"], caps: [.Fs, .Net] }\n    ]\n}\n')
    open(os.path.join(ws, "site", "package.blood"), "w").write(
        'Package {\n    name: "site"\n    version: "0.1.0"\n    entry: "site.main"\n    ffi: Ffi {}\n    deps: [\n'
        '        Dep { name: "bloodstro.islands", source: .Path { path: "../_fw/islands" }, caps: %s }\n'
        '        Dep { name: "http", source: .Blood, caps: %s }\n    ]\n}\n' % (CAPS, CAPS))
    dst_isl = os.path.join(ws, "_fw", "islands")
    os.makedirs(os.path.join(dst_isl, "src"), exist_ok=True)
    shutil.copyfile(os.path.join(isl_src, "package.blood"), os.path.join(dst_isl, "package.blood"))
    for rel_dir, _, files in os.walk(os.path.join(isl_src, "src")):
        for f in files:
            if not f.endswith(".blood") or f.endswith("_tests.blood"):
                continue
            s = os.path.join(rel_dir, f)
            rel = os.path.relpath(s, os.path.join(isl_src, "src"))
            d = os.path.join(dst_isl, "src", rel)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copyfile(s, d)
    open(os.path.join(ws, "site", "main.blood"), "w").write(driver_source(cases))

    def run_blood(args):
        return subprocess.run([BSRUN, "blood"] + args, cwd=ws, env=ENV, capture_output=True, text=True, timeout=900)

    r = run_blood(["pkg", "lock"])
    if r.returncode != 0:
        r = run_blood(["pkg", "lock", "--offline"])
        if r.returncode != 0:
            return None, "pkg lock failed: " + tail(r.stdout + r.stderr, 800)
    db = os.path.join(work, "drv-db")
    bin_p = os.path.join(ws, "bin", "drv")
    r = run_blood(["--db", db, "--store-branch", "r6hooks", "build", "site.main", "-o", bin_p, "--dev"])
    if r.returncode != 0:
        return None, "driver build failed: " + tail(r.stdout + r.stderr, 1200)
    out = subprocess.run([bin_p], cwd=ws, env=ENV, capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        return None, "driver run failed rc=%d: %s" % (out.returncode, tail(out.stderr + out.stdout, 800))
    return parse_driver(out.stdout), ""


def run_astro(cases, work):
    os.makedirs(work, exist_ok=True)
    json.dump(cases, open(os.path.join(work, "cases.json"), "w"))
    astro_dist = os.path.join(ASTRO_DIR, "node_modules", "astro", "dist")
    js_path = os.path.join(work, "ref.mjs")
    open(js_path, "w").write(NODE_SCRIPT.replace("ASTRO_DIST", astro_dist))
    r = subprocess.run(["node", js_path, work], cwd=work, env=ENV, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return {}, "astro ref failed: " + tail(r.stdout + r.stderr, 1200)
    return json.load(open(os.path.join(work, "astro-results.json"))), ""


def check_set_adapter(c, blk, ref):
    bo = an = None
    levels, errs, hints = [], [], []
    for line in blk:
        p = line.split("\t")
        if p[0] == "BO" and len(p) >= 2:
            bo = unesc(p[1])
        elif p[0] == "AN" and len(p) >= 2:
            an = unesc(p[1])
        elif line.startswith("L\t"):
            f = [unesc(x) for x in line[2:].split("\t")]
            if f[0] == "warn" and len(f) > 1:
                levels.append(["warn", f[1]])
            elif f[0] == "elog" and len(f) > 1:
                levels.append(["error", f[1]])
            elif f[0] == "log" and len(f) > 1:
                levels.append(["info", f[1]])
            elif f[0] == "error" and len(f) > 1:
                errs.append(f[1])
            elif f[0] == "hint" and len(f) > 1:
                hints.append(f[1])
    exp_err = ref["err"] if ref["err"] else None
    blood_err = errs[0] if errs else None
    hints_exp = [ref["hint"]] if ref["hint"] else []
    ok = (levels == ref["logs"] and blood_err == exp_err and len(errs) == (1 if exp_err else 0)
          and hints == hints_exp and bo == ref["buildOutput"] and an == ref["adapterName"])
    detail = "" if ok else ("levels ours=%r astro=%r; err ours=%r astro=%r; hints=%r/%r; bo=%r/%r an=%r/%r" % (
        levels, ref["logs"], blood_err, exp_err, hints, hints_exp, bo, ref["buildOutput"], an, ref["adapterName"]))
    return ok, detail


class HooksSuite:
    def __init__(self):
        self.site = types.SimpleNamespace(mode="preview")

    def run(self):
        work = os.path.join(TMP, "r6-hooks")
        os.makedirs(work, exist_ok=True)
        # Assign stable per-integration names for multi-setAdapter cases (matches Astro integration.name in conflicts).
        for idx, c in enumerate(ALL_CASES):
            if c["kind"] == "setAdapter":
                for i, a in enumerate(c["adapters"]):
                    a["_integName"] = ("integ-%s-a%d" % (c["id"], i)) if len(c["adapters"]) > 1 else c["id"]
                c["integ0"] = c["adapters"][0]["_integName"]
            elif c["kind"] == "createCodegenDir":
                c["root"] = os.path.join(work, "cg-blood-root")
                c["bloodDa"] = os.path.join(work, "cg-blood", ".astro")

        astro_res, aerr = run_astro(ALL_CASES, work)
        blood_blocks, berr = build_driver(ALL_CASES, work)

        for c in ALL_CASES:
            cid = c["id"]
            ref = astro_res.get(cid, {})
            if aerr or berr or cid not in astro_res or (blood_blocks is not None and cid not in blood_blocks):
                record(AREA, "U17 " + cid, "Astro 7.5.3 integration API", "runs on both sides", False,
                       "astro_err=%s blood_err=%s ref_present=%s blood_present=%s" % (aerr[:200], berr[:200], cid in astro_res, bool(blood_blocks and cid in blood_blocks)), suspect=SUSPECT)
                continue
            blk = blood_blocks[cid] if blood_blocks else []
            if c["kind"] == "setAdapter":
                ok, detail = check_set_adapter(c, blk, ref)
                record(AREA, "setAdapter " + cid, "Astro runHookConfigDone setAdapter / validateSetAdapter / validateSupportedFeatures",
                       "identical buildOutput, adapter, (level, message) logs, thrown error, hint and non-fatal error logs", ok, detail or "match", suspect=SUSPECT)
            elif c["kind"] == "addRenderer":
                lines = [[unesc(p) for p in l[2:].split("\t")] for l in blk if l.startswith("L\t")]
                rfields = [l for l in lines if l and l[0] == "renderer"]
                rends = [[r[1], r[2]] for r in rfields]
                # parse_hook_output appends astro:jsx last (unit-tested in cli/src/integrations.blood).
                rends = [x for x in rends if x[0] != "astro:jsx"] + [x for x in rends if x[0] == "astro:jsx"]
                berrs = [l[1] for l in lines if l and l[0] == "error"]
                errs_ok = (berrs == [ref["err"]] if ref["err"] else not berrs)
                ok = rends == ref["renderers"] and errs_ok and not ref["logs"]
                record(AREA, "addRenderer " + cid, "Astro runHookConfigSetup addRenderer (hooks.js:149-161, 250-252)",
                       "same renderer list (astro:jsx last) or exact error message", ok,
                       "match" if ok else "ours rend=%r errs=%r astro rend=%r err=%r logs=%r" % (rends, berrs, ref["renderers"], ref["err"], ref["logs"]), suspect=SUSPECT)
            elif c["kind"] == "createCodegenDir":
                cg = next((unesc(l[3:]) for l in blk if l.startswith("CG\t")), "")
                rel = os.path.relpath(cg, c["bloodDa"]) if cg else ""
                ok = bool(cg) and os.path.isdir(cg) and rel == ref["cgRel"] and ref["isDir"] and ref["err"] is None
                record(AREA, "createCodegenDir creates .astro/integrations/<name>/ like Astro", "Astro runHookConfigSetup createCodegenDir (hooks.js:206-210)",
                       "same relative dir and directory created", ok,
                       "ok" if ok else "ours=%r rel=%r astro_rel=%r ref=%r" % (cg, rel, ref["cgRel"], ref), suspect=SUSPECT)
            elif c["kind"] == "normalizeCodegenDir":
                got = [unesc(l[2:]) for l in blk if l.startswith("N\t")]
                exp = [v for _, v in ref["out"]]
                ok = got == exp
                record(AREA, "normalizeCodegenDir character escaping equals Astro", "hooks.js normalizeCodegenDir ([^\\w.-] -> _)",
                       "identical paths", ok, "ok" if ok else "ours=%r astro=%r" % (got, ref["out"]), suspect=SUSPECT)
            elif c["kind"] == "resolveMiddlewareMode":
                got = [unesc(l[2:]) for l in blk if l.startswith("M\t")]
                ok = got == ref["out"]
                record(AREA, "resolveMiddlewareMode precedence (middlewareMode > edgeMiddleware > classic) equals Astro", "adapter-utils.js resolveMiddlewareMode",
                       "identical modes", ok, "ok" if ok else "ours=%r astro=%r" % (got, ref["out"]), suspect=SUSPECT)
            elif c["kind"] == "refreshContent":
                kinds = [l[2:].split("\t")[0] for l in blk if l.startswith("L\t")]
                ok = ref["undefRet"] and ref["logs"] == [] and kinds == ["refresh"]
                record(AREA, "refreshContent is safe and non-fatal (no-op without content-layer collections, as Astro)", "Astro runHookServerSetup refreshContent (hooks.js:303-310)",
                       "resolves undefined / clean protocol line without warnings or errors", ok, "kinds=%r astro=%r" % (kinds, ref), suspect=SUSPECT)

        self._e2e(work)

    def _e2e(self, work):
        # 1. Real bloodstro build + real astro build: codegen dir + marker file and static adapter setAdapter succeed.
        b_root = os.path.join(work, "e2e-blood-ok")
        a_root = os.path.join(work, "e2e-astro-ok")
        for d in (b_root, a_root):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(os.path.join(d, "src", "pages"), exist_ok=True)
            os.makedirs(os.path.join(d, "integrations"), exist_ok=True)
        b_cfg = ('namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n'
                 '        site: "https://site.test"\n        output: .Static\n        integrations: ["site.integrations.u17"]\n    }\n}\n')
        open(os.path.join(b_root, "bloodstro.config.blood"), "w").write(b_cfg)
        open(os.path.join(b_root, "src", "pages", "index.bstro"), "w").write("<html><body><p>u17</p></body></html>\n")
        open(os.path.join(b_root, "integrations", "u17.blood"), "w").write(
            "namespace site.integrations.u17\n\n"
            "pub fn config_setup(mut api: bloodstro.islands.IntegrationApi) needs { std.sys.Fs } fails { std.sys.IoError } {\n"
            "    let dir = api.create_codegen_dir()?\n"
            "    std.sys.write_text(std.path.join(dir, \"marker.txt\"), \"cg-ok\")?\n"
            "    api.add_renderer(\"preact\", \"pkg/preact/server.mjs\")\n"
            "}\n\n"
            "pub fn config_done(mut api: bloodstro.islands.IntegrationApi) {\n"
            "    api.set_adapter(bloodstro.islands.AdapterSpec {\n"
            "        name: \"u17-static\"\n"
            "        features: bloodstro.islands.AdapterFeatures { build_output: \"static\" }\n"
            "        entrypoint_resolution: \"auto\"\n"
            "        static_output: bloodstro.islands.FeatureSupport { support: \"stable\" }\n"
            "    })\n"
            "}\n")
        br = subprocess.run([BIN, "build"], cwd=b_root, env=ENV, capture_output=True, text=True, timeout=600)
        b_log = br.stdout + br.stderr

        open(os.path.join(a_root, "package.json"), "w").write('{"name":"u17","type":"module"}')
        link_node_modules(os.path.join(ASTRO_DIR, "node_modules"), os.path.join(a_root, "node_modules"))
        open(os.path.join(a_root, "src", "pages", "index.astro"), "w").write("---\n---\n<html><body><p>u17</p></body></html>\n")
        open(os.path.join(a_root, "astro.config.mjs"), "w").write(
            "import { writeFileSync } from 'node:fs';\n"
            "const u17 = { name: 'site.integrations.u17', hooks: {\n"
            "  'astro:config:setup': ({ createCodegenDir }) => { writeFileSync(new URL('marker.txt', createCodegenDir()), 'cg-ok'); },\n"
            "  'astro:config:done': ({ setAdapter }) => setAdapter({ name: 'u17-static', adapterFeatures: { buildOutput: 'static' }, entrypointResolution: 'auto', supportedAstroFeatures: { staticOutput: 'stable' } }),\n"
            "} };\nexport default { site: 'https://site.test', integrations: [u17], devToolbar: { enabled: false } };\n")
        ar = subprocess.run(["node_modules/.bin/astro", "build"], cwd=a_root, env=ENV, capture_output=True, text=True, timeout=600)
        a_log = ar.stdout + ar.stderr

        rel = ".astro/integrations/site.integrations.u17/marker.txt"
        bm = open(os.path.join(b_root, rel)).read() if os.path.isfile(os.path.join(b_root, rel)) else None
        am = open(os.path.join(a_root, rel)).read() if os.path.isfile(os.path.join(a_root, rel)) else None
        ok = br.returncode == 0 and ar.returncode == 0 and bm == "cg-ok" and am == "cg-ok"
        record(AREA, "bloodstro build integration createCodegenDir + setAdapter matches astro build", "astro build with createCodegenDir + setAdapter",
               "both builds succeed and write the same codegen marker file", ok,
               "ok" if ok else "blood rc=%d bm=%r astro rc=%d am=%r b_log=%s a_log=%s" % (br.returncode, bm, ar.returncode, am, tail(b_log, 400), tail(a_log, 400)), suspect=SUSPECT)

        # 2. Conflicting setAdapter in config:done aborts both builds with the exact Astro conflict message.
        b_root2 = os.path.join(work, "e2e-blood-conflict")
        a_root2 = os.path.join(work, "e2e-astro-conflict")
        for d in (b_root2, a_root2):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(os.path.join(d, "src", "pages"), exist_ok=True)
        for name, ad in (("a", "one"), ("b", "two")):
            os.makedirs(os.path.join(b_root2, "integrations"), exist_ok=True)
            open(os.path.join(b_root2, "integrations", name + ".blood"), "w").write(
                "namespace site.integrations.%s\n\n"
                "pub fn config_done(mut api: bloodstro.islands.IntegrationApi) {\n"
                "    api.set_adapter(bloodstro.islands.AdapterSpec { name: \"%s\", entrypoint_resolution: \"auto\" })\n"
                "}\n" % (name, ad))
        open(os.path.join(b_root2, "bloodstro.config.blood"), "w").write(b_cfg.replace('["site.integrations.u17"]', '["site.integrations.a", "site.integrations.b"]'))
        open(os.path.join(b_root2, "src", "pages", "index.bstro"), "w").write("<html><body>x</body></html>\n")
        br2 = subprocess.run([BIN, "build"], cwd=b_root2, env=ENV, capture_output=True, text=True, timeout=600)
        b_log2 = br2.stdout + br2.stderr

        open(os.path.join(a_root2, "package.json"), "w").write('{"name":"u17c","type":"module"}')
        link_node_modules(os.path.join(ASTRO_DIR, "node_modules"), os.path.join(a_root2, "node_modules"))
        open(os.path.join(a_root2, "src", "pages", "index.astro"), "w").write("---\n---\n<html><body>x</body></html>\n")
        open(os.path.join(a_root2, "astro.config.mjs"), "w").write(
            "const a = { name: 'site.integrations.a', hooks: { 'astro:config:done': ({ setAdapter }) => setAdapter({ name: 'one', supportedAstroFeatures: {} }) } };\n"
            "const b = { name: 'site.integrations.b', hooks: { 'astro:config:done': ({ setAdapter }) => setAdapter({ name: 'two', supportedAstroFeatures: {} }) } };\n"
            "export default { integrations: [a, b], devToolbar: { enabled: false } };\n")
        ar2 = subprocess.run(["node_modules/.bin/astro", "build"], cwd=a_root2, env=ENV, capture_output=True, text=True, timeout=600)
        a_log2 = ar2.stdout + ar2.stderr
        msg = 'Integration "site.integrations.b" conflicts with "one". You can only configure one deployment integration.'
        ok2 = br2.returncode != 0 and ar2.returncode != 0 and msg in b_log2 and msg in a_log2
        record(AREA, "conflicting setAdapter in config:done fails bloodstro build and astro build with same message",
               "validateSetAdapter one-adapter rule (adapter-validation.js:12-14)", "non-zero exit and identical conflict message", ok2,
               "ok" if ok2 else "blood rc=%d has=%s astro rc=%d has=%s blog=%s alog=%s" % (br2.returncode, msg in b_log2, ar2.returncode, msg in a_log2, tail(b_log2, 500), tail(a_log2, 500)), suspect=SUSPECT)


def suites():
    return [HooksSuite()]
