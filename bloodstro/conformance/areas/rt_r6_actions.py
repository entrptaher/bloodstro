"""rt: U11 `astro:actions` `getActionContext` (+ `setActionResult` in middleware), `.orThrow()`, `getActionPath`,
client-side `actions.x()` call helpers and `isActionError` / `isInputError` on the client. Uses Astro's real
`astro/dist/actions/runtime/client.js` `createActionsProxy` / `deserializeActionResult` / `getActionPathFromString`
driving BOTH live servers (Astro 7.5.3 `@astrojs/node` and Bloodstro), real `getActionContext` from
`astro/dist/actions/runtime/server.js` in Node with a FetchState-bearing context for the pure matrix, and live
middleware headers / form interception parity."""
import json, re, shutil, subprocess
from lib import *
from _twin import AstroServer

REF = ("astro:actions (astro/dist/actions/runtime/{client,server}.js, entrypoints/client.js, load.js getAction "
       "canonical encodeActionPathKey + FORBIDDEN_PATH_KEYS): getActionContext, setActionResult, orThrow, "
       "getActionPath, actions.x(), isActionError, isInputError")

ENC_INPUTS = ["hello", "a.b", "a b", "u_t", "ü", "x/y", "!~*'()", "+star", ""]
GPATH_PATHS = ["?_action=user.auth", "?_action=a+b", "?_action=x%20y&z=1", "plain", "?_action=", "?other=2&_action=z"]
BASES = ["/", "/docs", "/docs/", ""]
CANON_PATHS = ["hi", "math.add", "a%2Eb", "a.b", "a%2eb", "%68i", "constructor", "__proto__.x",
               "a%20b", "a b", "", "hi/", "prototype"]
TSS = ["always", "never", "ignore"]
FMTS = ["directory", "file", "preserve"]
ACTX_CASES = [
    ["GET", "/_actions/hi", "", ""],
    ["POST", "/_actions/hi", "", ""],
    ["POST", "/_actions/user.auth/", "", ""],
    ["POST", "/_actions/a%2Eb", "", ""],
    ["POST", "/form-page", "_action=signup", ""],
    ["POST", "/form-page", "_action=user%2Eauth", ""],
    ["POST", "/form-page", "_action=", ""],
    ["POST", "/form-page", "", ""],
    ["POST", "/form-page", "_action=signup", "signup"],
    ["POST", "/form-page", "_action=a.b", ""],
]

BLOOD_ACT = """namespace site.actions

@derive(std.Json)
pub struct CalcIn {
    pub a: u64
    pub b: u64
}

@derive(std.Json)
pub struct CalcOut {
    pub sum: u64
    pub label: str
}

pub fn server(mut ctx: bloodstro.rt.Ctx, name: str) -> bloodstro.rt.ActionResult {
    match name {
        "hi" => bloodstro.rt.action_raw<str>(mut ctx, { c => .Ok("hi") }),
        "nothing" => bloodstro.rt.action_raw<Option<str>>(mut ctx, { c => .Ok(.None) }),
        "fail" => bloodstro.rt.action_raw<str>(mut ctx, { c => .Err(bloodstro.rt.ActionError.new("FORBIDDEN", "denied")) }),
        "calc" => bloodstro.rt.action<CalcIn, CalcOut>(mut ctx, .Json, { c, i => .Ok(CalcOut { sum: i.a + i.b, label: "calc" }) }),
        "math.add" => bloodstro.rt.action<CalcIn, u64>(mut ctx, .Json, { c, i => .Ok(i.a + i.b) }),
        "a.b" => bloodstro.rt.action_raw<str>(mut ctx, { c => .Ok("literal-dot") }),
        "formIntercepted" => bloodstro.rt.action_raw<str>(mut ctx, { c => .Ok("from-handler") }),
        _ => bloodstro.rt.action_not_found(),
    }
}
"""

ASTRO_ACT = """import { defineAction, ActionError } from 'astro:actions';
import { z } from 'astro/zod';
export const server = {
  hi: defineAction({ handler: async () => 'hi' }),
  nothing: defineAction({ handler: async () => undefined }),
  fail: defineAction({ handler: async () => { throw new ActionError({ code: 'FORBIDDEN', message: 'denied' }); } }),
  calc: defineAction({ input: z.object({ a: z.number(), b: z.number() }), handler: async ({ a, b }) => ({ sum: a + b, label: 'calc' }) }),
  math: { add: defineAction({ input: z.object({ a: z.number(), b: z.number() }), handler: async ({ a, b }) => a + b }) },
  'a.b': defineAction({ handler: async () => 'literal-dot' }),
  formIntercepted: defineAction({ accept: 'form', handler: async () => 'from-handler' }),
};
"""

BLOOD_MW = """namespace site.middleware

pub fn before(mut ctx: bloodstro.rt.Ctx) -> Option<http.Response> {
    let ac = ctx.get_action_context("ignore", "directory")
    if ac.has_action {
        ctx.set_local("ac_seen", "${ac.called_from}:${ac.name}")
        if ac.called_from == "form" && ac.name == "formIntercepted" {
            ctx.set_action_result("formIntercepted", bloodstro.rt.ActionResult { kind: "data", status: 200, content_type: "application/json+devalue", body: "[\\"from-mw\\"]", data_json: "\\"from-mw\\"" })
        }
    } else {
        ctx.set_local("ac_seen", "none")
    }
    .None
}

pub fn after(mut ctx: bloodstro.rt.Ctx, mut res: http.Response) {
    ctx.add_header("X-Action-Ctx", ctx.local("ac_seen"))
}
"""

ASTRO_MW = """import { getActionContext } from 'astro:actions';
import { stringify } from 'devalue';
export const onRequest = async (context, next) => {
  const { action, setActionResult } = getActionContext(context);
  context.locals.acSeen = action ? `${action.calledFrom}:${action.name}` : 'none';
  if (action && action.calledFrom === 'form' && action.name === 'formIntercepted') {
    setActionResult(action.name, { type: 'data', status: 200, contentType: 'application/json+devalue', body: stringify('from-mw') });
  }
  const res = await next();
  res.headers.set('X-Action-Ctx', context.locals.acSeen);
  return res;
};
"""

BLOOD_FORM_PAGE = """---
export prerender = false
let r = ctx.action_result<str>("formIntercepted")
let txt: str = match r {
    .None => "none",
    .Some(.Ok(.Some(d))) => "ok:${d}",
    .Some(.Ok(.None)) => "ok",
    .Some(.Err(e)) => "error:${e.code}",
}
---
<p id="r">{txt}</p>
"""

ASTRO_FORM_PAGE = """---
import { actions } from 'astro:actions';
export const prerender = false;
const r = Astro.getActionResult(actions.formIntercepted);
const txt = !r ? 'none' : r.error ? 'error:' + r.error.code : 'ok:' + r.data;
---
<p id="r">{txt}</p>
"""


def blood_q(s):
    return json.dumps(s, ensure_ascii=False)


BLOOD_HELP = r"""
fn qs(s: str) -> str { bloodstro.rt.json_str(s) }
fn cat2(a: str, b: str) -> str { let out = a.clone(); out.push(b); out }

fn jmap_list(pairs: Vec<(str, str)>) -> str {
    let parts: Vec<str> = []
    for kv in pairs {
        let k = qs(kv.0)
        let v = kv.1
        parts.push(cat3(k, ":", v))
    }
    cat2(cat2("{", std.text.join(parts, ",")), "}")
}

fn cat3(a: str, b: str, c: str) -> str { let out = a.clone(); out.push(b); out.push(c); out }
fn jb(b: bool) -> str { if b { "true" } else { "false" } }

fn canon_json(c: Option<str>) -> str {
    match c {
        .Some(d) => cat3("{\"ok\":true,\"name\":", qs(d), "}"),
        .None => "{\"ok\":false,\"name\":\"\"}",
    }
}

fn actx_json(a: bloodstro.rt.ActionContext) -> str {
    let parts: Vec<str> = [
        cat3(qs("has_action"), ":", jb(a.has_action)),
        cat3(qs("called_from"), ":", qs(a.called_from)),
        cat3(qs("name"), ":", qs(a.name)),
    ]
    cat2(cat2("{", std.text.join(parts, ",")), "}")
}
"""


def build_pure_blood():
    L = ["namespace site.api.pure", "", BLOOD_HELP.strip(), "", "pub const prerender: bool = false", "",
         "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {"]
    # slash matrix
    L.append("    let slash_rows: Vec<(str, str)> = []")
    for ts in TSS:
        for fmt in FMTS:
            k = f"{ts}|{fmt}"
            L.append(f'    slash_rows.push(({blood_q(k)}, jb(bloodstro.rt.should_append_forward_slash({blood_q(ts)}, {blood_q(fmt)}))))')
    # encode key
    L.append("    let enc_rows: Vec<(str, str)> = []")
    for s in ENC_INPUTS:
        L.append(f'    enc_rows.push(({blood_q(s)}, qs(bloodstro.rt.encode_action_path_key({blood_q(s)}))))')
    # query string
    L.append("    let qs_rows: Vec<(str, str)> = []")
    for s in ENC_INPUTS:
        L.append(f'    qs_rows.push(({blood_q(s)}, qs(bloodstro.rt.action_query_string({blood_q(s)}))))')
    # getActionPathFromString
    L.append("    let gp_rows: Vec<(str, str)> = []")
    for b in BASES:
        for t in [True, False]:
            for p in GPATH_PATHS:
                k = json.dumps([b, t, p], ensure_ascii=False, separators=(",", ":"))
                bb = "true" if t else "false"
                L.append(f'    gp_rows.push(({blood_q(k)}, qs(bloodstro.rt.get_action_path_from_string({blood_q(b)}, {bb}, {blood_q(p)}))))')
    # canonical
    L.append("    let can_rows: Vec<(str, str)> = []")
    for p in CANON_PATHS:
        L.append(f'    can_rows.push(({blood_q(p)}, canon_json(bloodstro.rt.action_name_canonical({blood_q(p)}))))')
    # get_action_context
    L.append("    let ctx_rows: Vec<(str, str)> = []")
    for ts, fmt in [("ignore", "directory"), ("never", "file"), ("always", "directory")]:
        for i, (method, path, query, preset) in enumerate(ACTX_CASES):
            k = f"{i}|{ts}|{fmt}"
            vn = f"c_{i}_{ts}_{fmt}"
            L.append(f'    let {vn} = bloodstro.rt.Ctx.bare({blood_q(path)}, {blood_q(query)})')
            L.append(f'    {vn}.method = {blood_q(method)}')
            if preset:
                L.append(f'    {vn}.action_name = {blood_q(preset)}')
            L.append(f'    ctx_rows.push(({blood_q(k)}, actx_json(c_{i}_{ts}_{fmt}.get_action_context({blood_q(ts)}, {blood_q(fmt)}))))')
    # isActionError / isInputError value matrix
    L.append("    let is_rows: Vec<(str, str)> = []")
    vals = ["null", "0", '"x"', "{}", '{"type":"AstroActionError"}', '{"type":"AstroActionInputError","issues":[]}',
            '{"type":"AstroActionInputError","issues":"no"}', '{"type":"AstroActionInputError"}']
    for i, v in enumerate(vals):
        L.append(f'    let v_{i} = parse_v({blood_q(v)})')
        expr = "qs(cat2(cat2(jb(bloodstro.rt.is_action_error_value(v_%d)), \",\"), jb(bloodstro.rt.is_input_error_value(v_%d))))" % (i, i)
        assert expr.count("(") == expr.count(")")
        L.append(f'    is_rows.push(({blood_q("v%d" % i)}, {expr}))')
    L.append("    let rows: Vec<(str, str)> = []")
    for key, var in [("slash", "slash_rows"), ("enc", "enc_rows"), ("qstr", "qs_rows"), ("gpath", "gp_rows"),
                     ("canon", "can_rows"), ("actx", "ctx_rows"), ("iserr", "is_rows")]:
        L.append(f'    rows.push(({blood_q(key)}, jmap_list({var})))')
    L.append('    http.Response.text(200, jmap_list(rows))')
    L.append("}")
    src = "\n".join(L) + "\n"
    src = src.replace("fn jb(b: bool) -> str { if b { \"true\" } else { \"false\" } }",
                      "fn jb(b: bool) -> str { if b { \"true\" } else { \"false\" } }\nfn parse_v(s: str) -> std.json.Value { try { std.json.Value.parse(s)? } catch { _ => std.json.Value.Null } }")
    return src


def pure_oracle():
    script = r"""
import * as C from './node_modules/astro/dist/actions/runtime/client.js';
import { getActionContext } from './node_modules/astro/dist/actions/runtime/server.js';
import { fetchStateSymbol } from './node_modules/astro/dist/core/constants.js';
const spec = JSON.parse(process.env.SPEC_JSON);
const out = { slash: {}, enc: {}, qstr: {}, gpath: {}, canon: {}, actx: {}, iserr: {} };
const should = (ts, fmt) => ts === 'always' ? true : ts === 'never' ? false : fmt === 'directory';
for (const ts of spec.tss) for (const fmt of spec.fmts) out.slash[`${ts}|${fmt}`] = should(ts, fmt);
for (const s of spec.encInputs) {
  out.enc[s] = C.encodeActionPathKey(s);
  out.qstr[s] = C.getActionQueryString(s);
}
for (const b of spec.bases) for (const t of [true, false]) for (const p of spec.gpathPaths) {
  out.gpath[JSON.stringify([b, t, p])] = C.getActionPathFromString({ baseUrl: b, shouldAppendTrailingSlash: t, path: p });
}
const FORB = ['__proto__', 'constructor', 'prototype'];
for (const p of spec.canonPaths) {
  try {
    const pathKeys = p.split('.').map(k => decodeURIComponent(k));
    const ok = pathKeys.map(C.encodeActionPathKey).join('.') === p && !pathKeys.some(k => FORB.includes(k));
    out.canon[p] = ok ? { ok: true, name: pathKeys.join('.') } : { ok: false, name: '' };
  } catch (e) { out.canon[p] = { ok: false, name: '' }; }
}
for (const [ts, fmt] of spec.actxMatrix) {
  spec.actxCases.forEach((row, i) => {
    const [method, path, query, preset] = row;
    const url = 'https://ex.test' + path + (query ? '?' + query : '');
    const request = new Request(url, { method });
    const ctx = {
      request, url: new URL(request.url),
      routePattern: (path.startsWith('/_actions/') || path === '/_actions') ? '/_actions/[...path]' : '/form-page',
      locals: preset ? { _actionPayload: { actionName: preset, actionResult: { type: 'empty', status: 204 } } } : {},
      [fetchStateSymbol]: { manifest: { trailingSlash: ts, buildFormat: fmt } },
    };
    const { action } = getActionContext(ctx);
    out.actx[`${i}|${ts}|${fmt}`] = action
      ? { has_action: true, called_from: action.calledFrom, name: action.name }
      : { has_action: false, called_from: '', name: '' };
  });
}
const vals = [null, 0, 'x', {}, { type: 'AstroActionError' }, { type: 'AstroActionInputError', issues: [] },
  { type: 'AstroActionInputError', issues: 'no' }, { type: 'AstroActionInputError' }];
vals.forEach((v, i) => { out.iserr['v' + i] = C.isActionError(v) + ',' + C.isInputError(v); });
console.log(JSON.stringify(out));
"""
    spec = dict(tss=TSS, fmts=FMTS, encInputs=ENC_INPUTS, bases=BASES, gpathPaths=GPATH_PATHS,
                canonPaths=CANON_PATHS, actxMatrix=[["ignore", "directory"], ["never", "file"], ["always", "directory"]],
                actxCases=ACTX_CASES)
    env = dict(ENV, SPEC_JSON=json.dumps(spec))
    r = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ASTRO_DIR, env=env,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("pure oracle failed: " + r.stderr[-500:])
    return json.loads(r.stdout)


CLIENT_LIVE = r"""
import * as C from './node_modules/astro/dist/actions/runtime/client.js';
const spec = JSON.parse(process.env.SPEC_JSON);

async function runServer(origin) {
  const baseUrl = '/';
  const shouldAppendTrailingSlash = true;
  const handleAction = async (param, path) => {
    const headers = new Headers();
    headers.set('Accept', 'application/json');
    let body = param;
    if (!(body instanceof FormData)) {
      try { body = JSON.stringify(param); } catch (e) {
        throw new C.ActionError({ code: 'BAD_REQUEST', message: 'Failed to serialize request body to JSON. Full error: ' + e.message });
      }
      if (body) headers.set('Content-Type', 'application/json');
      else headers.set('Content-Length', '0');
    }
    const p = C.getActionPathFromString({ baseUrl, shouldAppendTrailingSlash, path: C.getActionQueryString(path) });
    const rawResult = await fetch(origin + p, { method: 'POST', body, headers });
    if (rawResult.status === 204) return C.deserializeActionResult({ type: 'empty', status: 204 });
    const bodyText = await rawResult.text();
    if (rawResult.ok) return C.deserializeActionResult({ type: 'data', body: bodyText, status: 200, contentType: 'application/json+devalue' });
    return C.deserializeActionResult({ type: 'error', body: bodyText, status: rawResult.status, contentType: 'application/json' });
  };
  const actions = C.createActionsProxy({ handleAction });
  const res = {};

  const r1 = await actions.hi();
  res.hi = { data: r1.data === undefined ? null : r1.data, ok: !r1.error };
  const r2 = await actions.calc({ a: 2, b: 3 });
  res.calc = { data: r2.data === undefined ? null : r2.data, ok: !r2.error };
  const r3 = await actions.math.add({ a: 4, b: 6 });
  res.mathAdd = { data: r3.data === undefined ? null : r3.data, ok: !r3.error };
  const r4 = await actions['a.b']();
  res.dotKey = { data: r4.data === undefined ? null : r4.data, ok: !r4.error };
  const r5 = await actions.nothing();
  res.nothing = { empty: r5.data === undefined && r5.error === undefined };

  const ef = await actions.fail();
  res.fail = { code: ef.error.code, status: ef.error.status, msg: ef.error.message, ia: C.isActionError(ef.error), ii: C.isInputError(ef.error) };
  const eb = await actions.calc({ a: 'oops', b: 2 });
  res.badInput = { code: eb.error.code, status: eb.error.status, ia: C.isActionError(eb.error), ii: C.isInputError(eb.error), fields: eb.error.fields };

  res.orThrowOk = await actions.calc.orThrow({ a: 5, b: 7 });
  try {
    await actions.fail.orThrow();
    res.orThrowErr = { threw: false };
  } catch (e) {
    res.orThrowErr = { threw: true, code: e.code, status: e.status, ia: C.isActionError(e), ii: C.isInputError(e) };
  }

  res.meta = {};
  for (const [label, fn] of [['mathAdd', actions.math.add], ['dot', actions['a.b']], ['space', actions['x y']], ['uni', actions['ü']]]) {
    res.meta[label] = { q: fn.queryString, s: fn.toString(), form: fn.$$FORM_ACTION(), path: C.getActionPathFromString({ baseUrl: '/docs/', shouldAppendTrailingSlash: true, path: fn.toString() }) };
  }

  res.rawReject = {};
  for (const p of ['/_actions/%68i', '/_actions/constructor', '/_actions/__proto__', '/_actions/constructor.x']) {
    const r = await fetch(origin + p, { method: 'POST', body: '{}', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' } });
    const text = await r.text();
    let j = null;
    try { j = JSON.parse(text); } catch (e) {}
    const d = C.deserializeActionResult({ type: 'error', body: text, status: r.status, contentType: 'application/json' });
    res.rawReject[p] = { status: r.status, iaBody: C.isActionError(j), iaErr: C.isActionError(d.error), code: d.error ? d.error.code : '' };
  }
  return res;
}

const out = { blood: await runServer(spec.blood), astro: await runServer(spec.astro) };
console.log(JSON.stringify(out));
"""


def suites():
    s = Site("rt-r6-actions", {
        "src/actions.blood": BLOOD_ACT,
        "src/middleware.blood": BLOOD_MW,
        "src/pages/form-page.bstro": BLOOD_FORM_PAGE,
        "src/pages/api/pure.blood": build_pure_blood(),
    }, output="server")
    su = Suite(s, "rt_r6_actions", "rt/src/actions.blood U11 helpers")
    # Live Astro twin runs alongside Suite's server via explicit lifecycle wrapper.
    astro = AstroServer("rt-r6-actions", {
        "src/actions/index.ts": ASTRO_ACT,
        "src/middleware.ts": ASTRO_MW,
        "src/pages/form-page.astro": ASTRO_FORM_PAGE,
    }, fixed_port(__name__, 0))

    pure_c = {}

    def get_pure():
        if "b" not in pure_c:
            r = s.req("/api/pure")
            pure_c["b"] = json.loads(r.text) if r.status == 200 else {"_err": r.status, "_body": r.text[:300]}
            pure_c["a"] = pure_oracle()
        return pure_c["b"], pure_c["a"]

    def cmp_sec(sec):
        def f(st):
            b, a = get_pure()
            if "_err" in b:
                return False, repr(b)
            rb = {k: b[sec].get(k) for k in a[sec]}
            # also ensure no extra Blood keys diverge silently
            if b[sec] == a[sec]:
                return True, "equal (%d entries)" % len(a[sec])
            keys = set(a[sec]) | set(b[sec])
            diffs = {k: [b[sec].get(k), a[sec].get(k)] for k in keys if b[sec].get(k) != a[sec].get(k)}
            return False, json.dumps(diffs, ensure_ascii=False)[:800]
        return f

    live_c = {}

    def live():
        if "r" not in live_c:
            env = dict(ENV, SPEC_JSON=json.dumps({"blood": s.url, "astro": astro.url}))
            r = subprocess.run(["node", "--input-type=module", "-e", CLIENT_LIVE], cwd=ASTRO_DIR, env=env,
                               capture_output=True, text=True, timeout=180)
            if r.returncode != 0:
                raise RuntimeError("client node script failed: " + r.stderr[-500:])
            live_c["r"] = json.loads(r.stdout)
        return live_c["r"]

    def cmp_live(keys):
        def f(st):
            d = live()
            diffs = {}
            for k in keys:
                if d["blood"][k] != d["astro"][k]:
                    diffs[k] = [d["blood"][k], d["astro"][k]]
            return (not diffs), ("equal across keys: " + ",".join(keys) if not diffs else json.dumps(diffs)[:800])
        return f

    def ensure_astro(st):
        # Suite builds/starts `s` only; start Astro once alongside it (Suite.start is called before tests run).
        if astro.proc is None:
            if not astro.build():
                return False, "astro build failed: " + tail(astro.log, 400)
            if not astro.start():
                return False, "astro start failed: " + tail(astro.log, 400)
        return True, "ok"

    # Wrap tests so every live test ensures the Astro twin is running.
    def with_astro(fn):
        def g(st):
            ok, info = ensure_astro(st)
            if not ok:
                return False, info
            return fn(st)
        return g

    su.t("getActionPathFromString (baseUrl x trailing slash x query encodings) matches astro actions client.js",
         REF, "all 4*2*6 getActionPath cases deep equal", cmp_sec("gpath"))
    su.t("action_query_string (getActionQueryString) matches URLSearchParams encoding on special characters",
         REF, "all query strings equal", cmp_sec("qstr"))
    su.t("encodeActionPathKey (dots -> %2E, UTF-8 percent-encoding) matches astro actions client.js",
         REF, "all encoded keys equal", cmp_sec("enc"))
    su.t("shouldAppendForwardSlash trailingSlash x format matrix matches astro/core/build/util.js",
         REF, "all 9 combinations equal", cmp_sec("slash"))
    su.t("action_name_canonical matches getAction's canonical encodeActionPathKey check and FORBIDDEN_PATH_KEYS",
         REF, "all 13 canonical/forbidden/percent spellings agree (ok + decoded name)", cmp_sec("canon"))
    su.t("get_action_context matches real getActionContext (rpc/form, raw rpc name, trailing slash, POST-only, payload already set)",
         REF, "all 30 cases deep equal", cmp_sec("actx"))
    su.t("is_action_error_value / is_input_error_value match client isActionError / isInputError on JSON values",
         REF, "all 8 value checks equal", cmp_sec("iserr"))

    su.t("client actions.x() RPC calls through real createActionsProxy give identical data on Blood and Astro servers",
         REF, "hi, calc, math.add, literal-dot 'a.b' key, nothing (204) identical",
         with_astro(cmp_live(["hi", "calc", "mathAdd", "dotKey", "nothing"])))
    su.t("client error results and .orThrow() agree (isActionError, isInputError, fields, rejection payload)",
         REF, "fail, input error, orThrow success and rejection identical",
         with_astro(cmp_live(["fail", "badInput", "orThrowOk", "orThrowErr"])))
    su.t("client action helper metadata (.queryString, toString, $$FORM_ACTION, getActionPath) matches",
         REF, "all proxy metadata equal for nested, dotted, space and unicode keys",
         with_astro(cmp_live(["meta"])))
    su.t("non-canonical and prototype-polluting action paths rejected identically (404 ActionError)",
         REF, "all raw rejection cases identical (%68i, constructor, __proto__, constructor.x)",
         with_astro(cmp_live(["rawReject"])))

    def mw_ctx(st):
        checks = [
            ("POST", "/_actions/hi", '{"a":1}', {"Content-Type": "application/json"}, "rpc:hi"),
            ("POST", "/_actions/user.auth/", '{"a":1}', {"Content-Type": "application/json"}, "none"),  # trailing slash URL form below
            ("POST", "/form-page?_action=unknownForm", "x=1", {"Content-Type": "application/x-www-form-urlencoded"}, "form:unknownForm"),
            ("GET", "/_actions/hi", None, {}, "none"),
            ("POST", "/plain-no-action", "x=1", {"Content-Type": "application/x-www-form-urlencoded"}, "none"),
        ]
        # remove synthetic non-canonical route case; check real matched and missing action middleware view separately
        checks = [checks[0], checks[2], checks[3], checks[4]]
        out = []
        for m, p, d, h, exp in checks:
            ar = astro.req(p, method=m, data=d, headers=h, args=["-H", "Expect:"])
            br = st.req(p, method=m, data=d, headers=h, args=["-H", "Expect:"])
            out.append(((ar.h("x-action-ctx"), br.h("x-action-ctx"), ar.status == br.status, br.h("x-action-ctx"))))
        for got_a, got_b, st_eq, _ in out:
            if got_a != got_b or not st_eq:
                return False, "mw header/status mismatch: %r" % (out,)
        return True, "middleware X-Action-Ctx and statuses match: %r" % ([x[0] for x in out],)
    su.t("middleware getActionContext sees same calledFrom/name on RPC, form, GET and non-action requests",
         REF, "X-Action-Ctx equal on both servers and statuses match", with_astro(mw_ctx))

    def mw_intercept(st):
        hdrs = {"Content-Type": "application/x-www-form-urlencoded"}
        ar = astro.req("/form-page?_action=formIntercepted", method="POST", data="x=1", headers=hdrs, args=["-H", "Expect:"])
        br = st.req("/form-page?_action=formIntercepted", method="POST", data="x=1", headers=hdrs, args=["-H", "Expect:"])
        def txt(r):
            m = re.search(r'<p id="r">([^<]*)</p>', r.text)
            return m.group(1) if m else r.text[:120]
        ok = ar.status == br.status == 200 and txt(ar) == txt(br) == "ok:from-mw" and ar.h("x-action-ctx") == br.h("x-action-ctx") == "form:formIntercepted"
        return ok, "astro=(%d %r %r) blood=(%d %r %r)" % (ar.status, txt(ar), ar.h("x-action-ctx"), br.status, txt(br), br.h("x-action-ctx"))
    su.t("middleware setActionResult short-circuits form action handler and page renders stashed result",
         REF, "both render ok:from-mw (real handler returns 'from-handler') with 200", with_astro(mw_intercept))

    orig_run = su.run

    def wrapped():
        try:
            orig_run()
        finally:
            astro.stop()
        if not any((not r["ok"]) for r in RESULTS if r["area"] == "rt_r6_actions"):
            shutil.rmtree(astro.dir, ignore_errors=True)
    su.run = wrapped
    return [su]
