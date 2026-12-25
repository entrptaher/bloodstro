"""rt: U9 config `logger` (`entrypoint`, `config`) and `astro/logger/{json,node,compose,console}`:
line format, level filtering, SGR stripping, compose fan-out + flush/close, AstroLogger / AstroIntegrationLogger
level gating and labels, `normalizeLoggerConfig`, real async `loadLoggerDestination` and `loadOrCreateNodeLogger`
with user custom entrypoint files on disk and failure fallback. Expected values are produced by executing Astro 7.5.3's
own `astro/dist/core/logger/*` modules."""
import json, os, subprocess
from lib import *

REF = ("config.logger + astro/logger/{json,node,compose,console}: astro/dist/core/logger/impls/{json,console,node,compose}.js, "
       "core.js (AstroLogger, AstroIntegrationLogger, levels, isLogLevelEnabled, getEventPrefix), public.js (matchesLevel), "
       "utils.js (normalizeLoggerConfig), load.js (loadLoggerDestination, loadOrCreateNodeLogger)")

LEVELS = ["debug", "info", "warn", "error", "silent", "bogus", ""]
EVENTS = [
    {"label": "router", "level": "info", "message": "plain message", "newLine": True},
    {"label": "", "level": "info", "message": "no label", "newLine": True},
    {"label": "", "level": "warn", "message": "warn empty label", "newLine": False},
    {"label": "build", "level": "warn", "message": "\x1b[33mcolored\x1b[0m warn", "newLine": True},
    {"label": "router", "level": "error", "message": "boom \"quoted\"\nline2\t\\end", "newLine": False},
    {"label": "SKIP_FORMAT", "level": "info", "message": "raw \x1b[1;32mgreen\x1b[0m skip", "newLine": True},
    {"label": "SKIP_FORMAT", "level": "error", "message": "raw err", "newLine": False},
    {"label": "x y", "level": "debug", "message": "\x1b[mempty-params\x1b[38;5;123m256\x1b[0m end", "newLine": True},
    {"label": "u", "level": "info", "message": "ü 😀 \x1b[foobad \x1b[31 unclosed \x1b[;m semi", "newLine": True},
    {"label": "s", "level": "silent", "message": "silent level event", "newLine": True},
    {"label": "u", "level": "bogus", "message": "unknown level", "newLine": True},
    {"label": "empty", "level": "info", "message": "", "newLine": True},
]
TS = "TS"
ROOT_PATH = "/opt/astro-test"

CUSTOM_MJS = r"""
export default function customLogger(config = {}) {
  const tag = config.tag === undefined ? 'D' : config.tag;
  const dest = {
    write(ev) {
      const nl = ev.newLine === false ? 0 : 1;
      const line = `CUSTOM:${tag}:${ev.level}:${ev.label}:${ev.message}:${nl}`;
      if (ev.level === 'error') console.error(line); else console.info(line);
    },
  };
  if (!config.noFlush) dest.flush = () => { console.info('FLUSH:' + tag); };
  if (!config.noClose) dest.close = () => { console.error('CLOSE:' + tag); };
  return dest;
}
"""

NORM_CASES = [
    {"entrypoint": "astro/logger/json"},
    {"entrypoint": "astro/logger/json", "config": {"pretty": True, "level": "warn"}},
    {"entrypoint": "./loggers/custom.mjs", "config": {"tag": "x"}},
    {"entrypoint": "../shared/l.mjs"},
    {"entrypoint": "/opt/other/l.mjs", "config": {}},
    {"entrypoint": "@acme/logger", "config": {"a": [1, 2, "ü"]}},
    {"entrypoint": "file:///opt/astro-test/u.mjs", "isUrl": True, "config": {"k": "v"}},
    {"entrypoint": "astro/logger/compose"},
    {"entrypoint": "astro/logger/compose", "config": {"loggers": [
        {"entrypoint": "astro/logger/json", "config": {"pretty": True}},
        {"entrypoint": "./c.mjs", "config": {"tag": "t"}},
        {"entrypoint": "astro/logger/compose", "config": {"loggers": [{"entrypoint": "astro/logger/node"}]}},
    ]}},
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


def ev_blood(e):
    nl = "true" if e["newLine"] else "false"
    return ("bloodstro.rt.logger.LogEvent { label: %s, level: %s, message: %s, new_line: %s }"
            % (bq(e["label"]), bq(e["level"]), bq(e["message"]), nl))


def ev_vec_blood():
    return "[" + ", ".join(ev_blood(e) for e in EVENTS) + "]"


def lcfg_blood(c):
    ep = c["entrypoint"]
    is_url = "true" if c.get("isUrl") else "false"
    cj = ""
    if "config" in c:
        cj = json.dumps(c["config"], ensure_ascii=False, separators=(",", ":"))
    elif "config_json" in c:
        cj = c["config_json"]
    lsrc = c.get("loggers") or (c.get("config") or {}).get("loggers", [])
    loggers = ",".join(lcfg_blood(x) for x in lsrc)
    return ("bloodstro.rt.logger.LoggerConfig { entrypoint: %s, config_json: %s, loggers: [%s], is_url: %s }"
            % (bq(ep), bq(cj), loggers, is_url))


HELPERS = r"""
fn qs(s: str) -> str { bloodstro.rt.json_str(s) }

fn jb(b: bool) -> str { if b { "true" } else { "false" } }

fn jstr_list(v: Vec<str>) -> str {
    let parts: Vec<str> = []
    for s in v { parts.push(qs(s)) }
    "[${std.text.join(parts, ",")}]"
}

fn jwrites(w: Vec<bloodstro.rt.logger.LogWrite>) -> str {
    let parts: Vec<str> = []
    for x in w { parts.push("[${qs(x.sink)},${qs(x.text)}]") }
    "[${std.text.join(parts, ",")}]"
}

fn jmap(pairs: Vec<(str, str)>) -> str {
    let parts: Vec<str> = []
    for kv in pairs { parts.push("${qs(kv.0)}:${kv.1}") }
    "{${std.text.join(parts, ",")}}"
}

fn custom_handler(tag: str, ev: bloodstro.rt.logger.LogEvent) -> Vec<bloodstro.rt.logger.LogWrite> {
    let nl = if ev.new_line { "1" } else { "0" }
    let sink = if ev.level == "error" { "error" } else { "info" }
    [bloodstro.rt.logger.LogWrite { sink: sink, text: "CUSTOM:${tag}:${ev.level}:${ev.label}:${ev.message}:${nl}" }]
}

fn hook_fn(which: str, tag: str) -> Vec<str> {
    if which == "flush" && tag != "noflush" { return ["info|FLUSH:${tag}"] }
    if which == "close" && tag != "noclose" { return ["error|CLOSE:${tag}"] }
    []
}

fn ext_tag(cjson: str) -> str {
    if cjson.is_empty() { return "D" }
    let v: std.json.Value = try { std.json.Value.parse(cjson)? } catch { _ => std.json.Value.Null }
    let tv: std.json.Value = try { v.get("tag")? } catch { _ => std.json.Value.Null }
    match tv { std.json.Value.Str { value } => value, _ => "D" }
}

fn custom_load(ep: str, cjson: str) -> Result<bloodstro.rt.logger.LogDest, str> {
    if ep.ends_with("custom-logger.mjs") {
        return .Ok(bloodstro.rt.logger.LogDest.Custom { tag: ext_tag(cjson) })
    }
    .Err("not a fixture module")
}

fn concat_w(a: Vec<bloodstro.rt.logger.LogWrite>, b: Vec<bloodstro.rt.logger.LogWrite>) -> Vec<bloodstro.rt.logger.LogWrite> {
    let out = a.clone()
    for x in b { out.push(x.clone()) }
    out
}

fn load_row(r: Result<bloodstro.rt.logger.LogDest, bloodstro.rt.logger.LogLoadError>, events: Vec<bloodstro.rt.logger.LogEvent>, ts: str) -> str {
    match r {
        .Ok(d) => {
            let out: Vec<bloodstro.rt.logger.LogWrite> = []
            for ev in events { out = concat_w(out, bloodstro.rt.logger.write_dest(d, ev, ts, custom_handler)) }
            jmap([("writes", jwrites(out)), ("flush", jstr_list(bloodstro.rt.logger.flush_dest(d, hook_fn))), ("close", jstr_list(bloodstro.rt.logger.close_dest(d, hook_fn)))])
        },
        .Err(e) => jmap([("name", qs(e.name)), ("message", qs(e.message))]),
    }
}

fn err_json(r: Result<bloodstro.rt.logger.LogDest, bloodstro.rt.logger.LogLoadError>) -> str {
    match r {
        .Ok(d) => "\"loaded\"",
        .Err(e) => jmap([("name", qs(e.name)), ("message", qs(e.message))]),
    }
}

fn logger_gated_seq(level: str, dest: bloodstro.rt.logger.LogDest, ts: str) -> Vec<bloodstro.rt.logger.LogWrite> {
    let l = bloodstro.rt.logger.Logger { level: level.clone(), dest: dest.clone() }
    let out: Vec<bloodstro.rt.logger.LogWrite> = []
    out = concat_w(out, l.info("router", "m1", true, ts, custom_handler))
    out = concat_w(out, l.info("router", "m2", false, ts, custom_handler))
    out = concat_w(out, l.warn("", "w1", true, ts, custom_handler))
    out = concat_w(out, l.error("build", "e1", false, ts, custom_handler))
    out = concat_w(out, l.warn("build", "w2", true, ts, custom_handler))
    out = concat_w(out, l.debug("dbg", "d1"))
    out
}

fn integration_seq(level: str, ts: str) -> Vec<bloodstro.rt.logger.LogWrite> {
    let l = bloodstro.rt.logger.Logger { level: level.clone(), dest: bloodstro.rt.logger.LogDest.Node { level: "debug" } }
    let il = l.fork_integration_logger("integ")
    let f = il.fork("sub")
    let out: Vec<bloodstro.rt.logger.LogWrite> = []
    out = concat_w(out, il.info("one", ts, custom_handler))
    out = concat_w(out, il.warn("two", ts, custom_handler))
    out = concat_w(out, il.error("three", ts, custom_handler))
    out = concat_w(out, f.info("four", ts, custom_handler))
    out = concat_w(out, l.info("plain", "outer", true, ts, custom_handler))
    out
}
"""


def build_blood_source(custom_path):
    load_cases = [
        {"entrypoint": "astro/logger/json"},
        {"entrypoint": "astro/logger/json", "config": {"pretty": True, "level": "warn"}},
        {"entrypoint": "astro/logger/console", "config": {"level": "warn"}},
        {"entrypoint": "astro/logger/node"},
        {"entrypoint": "astro/logger/compose", "loggers": [
            {"entrypoint": "astro/logger/json", "config": {"level": "error"}},
            {"entrypoint": "astro/logger/console"},
        ]},
        {"entrypoint": custom_path, "config": {"tag": "solo"}},
        {"entrypoint": "astro/logger/compose", "loggers": [
            {"entrypoint": "astro/logger/json", "config": {"level": "error"}},
            {"entrypoint": custom_path, "config": {"tag": "cmp"}},
        ]},
    ]
    L = ["namespace site.api.logger", "", HELPERS.strip(), "", "pub const prerender: bool = false", "",
         "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {", "    let top: Vec<(str, str)> = []"]
    L.append("    let mrows: Vec<(str, str)> = []")
    L.append("    let irows: Vec<(str, str)> = []")
    for a in LEVELS:
        for b in LEVELS:
            k = bq(a + "|" + b)
            L.append(f'    mrows.push(({k}, jb(bloodstro.rt.logger.matches_level({bq(a)}, {bq(b)}))))')
            L.append(f'    irows.push(({k}, jb(bloodstro.rt.logger.is_log_level_enabled({bq(a)}, {bq(b)}))))')
    L.append('    top.push(("matches", jmap(mrows)))')
    L.append('    top.push(("enabled", jmap(irows)))')

    L.append("    let jrows: Vec<(str, str)> = []")
    jcfgs = [("info", False), ("info", True), ("debug", False), ("warn", True), ("error", False), ("silent", False)]
    for ci, (lv, pretty) in enumerate(jcfgs):
        L.append(f'    let jd{ci} = bloodstro.rt.logger.LogDest.Json {{ level: {bq(lv)}, pretty: {str(pretty).lower()} }}')
        L.append(f'    let jw{ci}: Vec<bloodstro.rt.logger.LogWrite> = []')
        for e in EVENTS:
            L.append(f'    jw{ci} = concat_w(jw{ci}, bloodstro.rt.logger.write_dest(jd{ci}, {ev_blood(e)}, "{TS}", custom_handler))')
        L.append(f'    jrows.push(({bq(str(ci))}, jwrites(jw{ci})))')
    L.append('    top.push(("json", jmap(jrows)))')

    for kind, variant in [("console", "Console"), ("node", "Node")]:
        L.append(f"    let {kind}rows: Vec<(str, str)> = []")
        for ci, lv in enumerate(["debug", "info", "error"]):
            L.append(f'    let {kind}{ci} = bloodstro.rt.logger.LogDest.{variant} {{ level: {bq(lv)} }}')
            L.append(f'    let {kind}w{ci}: Vec<bloodstro.rt.logger.LogWrite> = []')
            for e in EVENTS:
                L.append(f'    {kind}w{ci} = concat_w({kind}w{ci}, bloodstro.rt.logger.write_dest({kind}{ci}, {ev_blood(e)}, "{TS}", custom_handler))')
            L.append(f'    {kind}rows.push(({bq(str(ci))}, jwrites({kind}w{ci})))')
        L.append(f'    top.push(("{kind}", jmap({kind}rows)))')

    L.append('''    let cd = bloodstro.rt.logger.LogDest.Compose { parts: [
        bloodstro.rt.logger.LogDest.Json { level: "info", pretty: false },
        bloodstro.rt.logger.LogDest.Custom { tag: "a" },
        bloodstro.rt.logger.LogDest.Custom { tag: "noflush" },
        bloodstro.rt.logger.LogDest.Console { level: "debug" },
        bloodstro.rt.logger.LogDest.Custom { tag: "noclose" },
        bloodstro.rt.logger.LogDest.Json { level: "error", pretty: true }
    ] }''')
    L.append("    let cw: Vec<bloodstro.rt.logger.LogWrite> = []")
    for e in EVENTS[:7]:
        L.append(f'    cw = concat_w(cw, bloodstro.rt.logger.write_dest(cd, {ev_blood(e)}, "{TS}", custom_handler))')
    L.append('    let crows: Vec<(str, str)> = [("write", jwrites(cw)), ("flush", jstr_list(bloodstro.rt.logger.flush_dest(cd, hook_fn))), ("close", jstr_list(bloodstro.rt.logger.close_dest(cd, hook_fn)))]')
    L.append('    top.push(("compose", jmap(crows)))')

    L.append("    let lrows: Vec<(str, str)> = []")
    for lv in ["debug", "info", "warn", "error", "silent"]:
        L.append(f'    lrows.push(({bq(lv)}, jwrites(logger_gated_seq({bq(lv)}, bloodstro.rt.logger.LogDest.Node {{ level: "debug" }}, "{TS}"))))')
    L.append(f'    lrows.push(("combo", jwrites(logger_gated_seq("info", bloodstro.rt.logger.LogDest.Json {{ level: "warn", pretty: false }}, "{TS}"))))')
    L.append('    top.push(("loggerGating", jmap(lrows)))')

    L.append("    let irows2: Vec<(str, str)> = []")
    for lv in ["debug", "info", "warn", "error"]:
        L.append(f'    irows2.push(({bq(lv)}, jwrites(integration_seq({bq(lv)}, "{TS}"))))')
    L.append('    top.push(("integration", jmap(irows2)))')

    L.append("    let nrows: Vec<(str, str)> = []")
    for i, c in enumerate(NORM_CASES):
        L.append(f'    nrows.push(({bq(str(i))}, bloodstro.rt.logger.normalize_logger_json({lcfg_blood(c)}, {bq(ROOT_PATH)})))')
    L.append('    top.push(("norm", jmap(nrows)))')

    L.append("    let ldrows: Vec<(str, str)> = []")
    for i, c in enumerate(load_cases):
        L.append(f'    ldrows.push(({bq(str(i))}, load_row(bloodstro.rt.logger.load_logger_destination({lcfg_blood(c)}, {bq(ROOT_PATH)}, custom_load), {ev_vec_blood()}, "{TS}")))')
    L.append('    top.push(("load", jmap(ldrows)))')
    L.append(f'    top.push(("loadErr", err_json(bloodstro.rt.logger.load_logger_destination({lcfg_blood({"entrypoint": "/nonexistent-rt-logger/logger.mjs"})}, {bq(ROOT_PATH)}, custom_load))))')
    comp_err = {"entrypoint": "astro/logger/compose", "loggers": [{"entrypoint": "astro/logger/json"}, {"entrypoint": "/nonexistent-rt-logger/child.mjs"}]}
    L.append(f'    top.push(("composeErr", err_json(bloodstro.rt.logger.load_logger_destination({lcfg_blood(comp_err)}, {bq(ROOT_PATH)}, custom_load))))')

    L.append("    let orows: Vec<(str, str)> = []")
    via_cfg = lcfg_blood({"entrypoint": custom_path, "config": {"tag": "viaCfg"}})
    L.append(f'''    match bloodstro.rt.logger.load_logger_destination({via_cfg}, {bq(ROOT_PATH)}, custom_load) {{
        .Ok(d) => {{
            let l = bloodstro.rt.logger.Logger {{ level: "warn", dest: d }}
            let out = l.info("L", "i1", true, "{TS}", custom_handler)
            out = concat_w(out, l.warn("L", "w1", true, "{TS}", custom_handler))
            out = concat_w(out, l.error("L", "e1", false, "{TS}", custom_handler))
            orows.push(("viaCfg", jwrites(out)))
        }},
        .Err(e) => orows.push(("viaCfg", qs(e.message))),
    }}''')
    via_json = lcfg_blood({"entrypoint": "astro/logger/json", "config": {"pretty": True}})
    L.append(f'''    match bloodstro.rt.logger.load_logger_destination({via_json}, {bq(ROOT_PATH)}, custom_load) {{
        .Ok(d) => {{
            let l = bloodstro.rt.logger.Logger {{ level: "info", dest: d }}
            let out = l.info("L", "hi", true, "{TS}", custom_handler)
            out = concat_w(out, l.error("L", "bad", true, "{TS}", custom_handler))
            orows.push(("viaCfgJson", jwrites(out)))
        }},
        .Err(e) => orows.push(("viaCfgJson", qs(e.message))),
    }}''')
    L.append(f'    orows.push(("fallback", jwrites((bloodstro.rt.logger.Logger {{ level: "error", dest: bloodstro.rt.logger.LogDest.Node {{ level: "info" }} }}).error("r", "err-line", true, "{TS}", custom_handler))))')
    L.append(f'    orows.push(("default", jwrites(concat_w((bloodstro.rt.logger.Logger {{ level: "info", dest: bloodstro.rt.logger.LogDest.Node {{ level: "info" }} }}).info("r", "inf-line", true, "{TS}", custom_handler), (bloodstro.rt.logger.Logger {{ level: "info", dest: bloodstro.rt.logger.LogDest.Node {{ level: "info" }} }}).warn("", "w-line", false, "{TS}", custom_handler)))))')
    L.append('    top.push(("orCreate", jmap(orows)))')

    L.append("    http.Response.text(200, jmap(top))")
    L.append("}")
    return "\n".join(L) + "\n", load_cases


NODE_ORACLE = r"""
import * as P from './node_modules/astro/dist/core/logger/public.js';
import { AstroLogger, isLogLevelEnabled } from './node_modules/astro/dist/core/logger/core.js';
import jsonDest from './node_modules/astro/dist/core/logger/impls/json.js';
import consoleDest from './node_modules/astro/dist/core/logger/impls/console.js';
import nodeDest from './node_modules/astro/dist/core/logger/impls/node.js';
import composeDest from './node_modules/astro/dist/core/logger/impls/compose.js';
import { normalizeLoggerConfig } from './node_modules/astro/dist/core/logger/utils.js';
import { loadLoggerDestination, loadOrCreateNodeLogger } from './node_modules/astro/dist/core/logger/load.js';

const spec = JSON.parse(process.env.SPEC_JSON);
const LEVELS = spec.levels, EVENTS = spec.events, TS = spec.ts;
const out = {};

out.matches = {}; out.enabled = {};
for (const a of LEVELS) for (const b of LEVELS) {
  out.matches[`${a}|${b}`] = P.matchesLevel(a, b);
  out.enabled[`${a}|${b}`] = isLogLevelEnabled(a, b);
}

function capture(fn, mode = 'console') {
  const logs = [];
  const oi = console.info, oe = console.error, os = process.stdout.write.bind(process.stdout), es = process.stderr.write.bind(process.stderr);
  console.info = (...args) => { logs.push(['info', args.join(' ')]); };
  console.error = (...args) => { logs.push(['error', args.join(' ')]); };
  if (mode === 'node') {
    process.stdout.write = (c) => { logs.push(['stdout', String(c)]); return true; };
    process.stderr.write = (c) => { logs.push(['stderr', String(c)]); return true; };
  }
  try { fn(); } finally { console.info = oi; console.error = oe; process.stdout.write = os; process.stderr.write = es; }
  return logs.map(([s, t]) => [s, t.replace(/^\d{2}:\d{2}:\d{2}/, TS)]);
}

function captureHooks(fn) {
  const logs = [];
  const oi = console.info, oe = console.error;
  console.info = (a) => logs.push('info|' + a);
  console.error = (a) => logs.push('error|' + a);
  try { fn(); } finally { console.info = oi; console.error = oe; }
  return logs;
}

const jcfgs = [{level:'info',pretty:false},{level:'info',pretty:true},{level:'debug',pretty:false},{level:'warn',pretty:true},{level:'error',pretty:false},{level:'silent',pretty:false}];
out.json = {};
jcfgs.forEach((c, i) => { out.json[String(i)] = capture(() => { const d = jsonDest(c); for (const e of EVENTS) d.write(e); }); });

out.console = {}; out.node = {};
[ 'debug', 'info', 'error' ].forEach((lv, i) => {
  out.console[String(i)] = capture(() => { const d = consoleDest({ level: lv }); for (const e of EVENTS) d.write(e); });
  out.node[String(i)] = capture(() => { const d = nodeDest({ level: lv }); for (const e of EVENTS) d.write(e); }, 'node');
});

function makeCustom(cfg = {}) {
  const tag = cfg.tag === undefined ? 'D' : cfg.tag;
  const dest = {
    write(ev) {
      const nl = ev.newLine === false ? 0 : 1;
      const line = `CUSTOM:${tag}:${ev.level}:${ev.label}:${ev.message}:${nl}`;
      if (ev.level === 'error') console.error(line); else console.info(line);
    },
  };
  if (!cfg.noFlush) dest.flush = () => { console.info('FLUSH:' + tag); };
  if (!cfg.noClose) dest.close = () => { console.error('CLOSE:' + tag); };
  return dest;
}

const cd = composeDest([
  jsonDest({ level: 'info', pretty: false }),
  makeCustom({ tag: 'a' }),
  makeCustom({ tag: 'noflush', noFlush: true }),
  consoleDest({ level: 'debug' }),
  makeCustom({ tag: 'noclose', noClose: true }),
  jsonDest({ level: 'error', pretty: true }),
]);
out.compose = {
  write: capture(() => { for (const e of EVENTS.slice(0, 7)) cd.write(e); }),
  flush: captureHooks(() => cd.flush()),
  close: captureHooks(() => cd.close()),
};

out.loggerGating = {};
for (const lv of ['debug', 'info', 'warn', 'error', 'silent']) {
  out.loggerGating[lv] = capture(() => {
    const l = new AstroLogger({ level: lv, destination: nodeDest({ level: 'debug' }) });
    l.info('router', 'm1'); l.info('router', 'm2', false); l.warn('', 'w1'); l.error('build', 'e1', false); l.warn('build', 'w2', true); l.debug('dbg', 'd1');
  }, 'node');
}
out.loggerGating.combo = capture(() => {
  const l = new AstroLogger({ level: 'info', destination: jsonDest({ level: 'warn', pretty: false }) });
  l.info('router', 'm1'); l.info('router', 'm2', false); l.warn('', 'w1'); l.error('build', 'e1', false); l.warn('build', 'w2', true); l.debug('dbg', 'd1');
});

out.integration = {};
for (const lv of ['debug', 'info', 'warn', 'error']) {
  out.integration[lv] = capture(() => {
    const l = new AstroLogger({ level: lv, destination: nodeDest({ level: 'debug' }) });
    const il = l.forkIntegrationLogger('integ');
    const f = il.fork('sub');
    il.info('one'); il.warn('two'); il.error('three'); f.info('four'); l.info('plain', 'outer');
  }, 'node');
}

const rootURL = new URL('file://' + spec.rootPath + '/');
out.norm = {};
spec.normCases.forEach((c, i) => {
  const o = { entrypoint: c.isUrl ? new URL(c.entrypoint) : c.entrypoint };
  if ('config' in c) o.config = c.config;
  out.norm[String(i)] = normalizeLoggerConfig(o, rootURL);
});

async function loadRow(cfg) {
  const d = await loadLoggerDestination(cfg, rootURL);
  const hasNode = JSON.stringify(cfg).includes('astro/logger/node');
  const writes = capture(() => { for (const e of EVENTS) d.write(e); }, hasNode ? 'node' : 'console');
  const flush = d.flush ? captureHooks(() => d.flush()) : [];
  const close = d.close ? captureHooks(() => d.close()) : [];
  return { writes, flush, close };
}

const loadCfgJs = (c) => {
  const o = { entrypoint: c.entrypoint };
  if ('config' in c) o.config = c.config;
  if (c.loggers) o.config = { loggers: c.loggers.map(loadCfgJs) };
  return o;
};

out.load = {};
for (let i = 0; i < spec.loadCases.length; i++) out.load[String(i)] = await loadRow(loadCfgJs(spec.loadCases[i]));

async function errOf(cfg) {
  try { await loadLoggerDestination(cfg, rootURL); return { ok: true }; }
  catch (e) { return { name: e.name, message: e.message }; }
}
out.loadErr = await errOf({ entrypoint: '/nonexistent-rt-logger/logger.mjs' });
out.composeErr = await errOf({ entrypoint: 'astro/logger/compose', config: { loggers: [{ entrypoint: 'astro/logger/json' }, { entrypoint: '/nonexistent-rt-logger/child.mjs' }] } });

out.orCreate = {};
{
  const lg = await loadOrCreateNodeLogger({ logger: { entrypoint: spec.customPath, config: { tag: 'viaCfg' } } }, { logLevel: 'warn' });
  out.orCreate.viaCfg = capture(() => { lg.info('L', 'i1'); lg.warn('L', 'w1'); lg.error('L', 'e1', false); });
}
{
  const lg = await loadOrCreateNodeLogger({ logger: { entrypoint: 'astro/logger/json', config: { pretty: true } } }, {});
  out.orCreate.viaCfgJson = capture(() => { lg.info('L', 'hi'); lg.error('L', 'bad'); });
}
{
  const lg = await loadOrCreateNodeLogger({ logger: { entrypoint: '/nonexistent-rt-logger/fallback.mjs' } }, { logLevel: 'error' });
  out.orCreate.fallback = capture(() => { lg.info('r', 'skip'); lg.error('r', 'err-line'); }, 'node');
}
{
  const lg = await loadOrCreateNodeLogger({}, {});
  out.orCreate.default = capture(() => { lg.info('r', 'inf-line'); lg.warn('', 'w-line', false); }, 'node');
}

console.log(JSON.stringify(out));
"""


def suites():
    custom_path = os.path.join(TMP, "rt-r6-custom-logger.mjs")
    with open(custom_path, "w") as f:
        f.write(CUSTOM_MJS)
    blood_src, load_cases = build_blood_source(custom_path)

    s = Site("rt-r6-logger", {"src/pages/api/logger.blood": blood_src}, output="server")
    su = Suite(s, "rt_r6_logger", "rt/src/logger.blood U9 logger entrypoints, formats, levels, config loader")
    cache = {}

    def expected():
        if "a" not in cache:
            spec = {"levels": LEVELS, "events": EVENTS, "ts": TS, "rootPath": ROOT_PATH,
                    "normCases": NORM_CASES, "loadCases": load_cases, "customPath": custom_path}
            env = dict(ENV, SPEC_JSON=json.dumps(spec, ensure_ascii=False), NO_COLOR="1")
            r = subprocess.run(["node", "--input-type=module", "-e", NODE_ORACLE], cwd=ASTRO_DIR, env=env,
                               capture_output=True, text=True, timeout=180)
            if r.returncode != 0:
                raise RuntimeError("logger oracle failed: " + r.stderr[-1000:])
            cache["a"] = json.loads(r.stdout)
        return cache["a"]

    def got(st):
        if "b" not in cache:
            resp = st.req("/api/logger")
            if resp.status != 200:
                raise RuntimeError("blood /api/logger %s: %s" % (resp.status, resp.text[:500]))
            cache["b"] = json.loads(resp.text)
        return cache["b"]

    def cmp_map(key):
        def f(st):
            b, a = got(st)[key], expected()[key]
            if b == a:
                n = len(a) if isinstance(a, (dict, list)) else 1
                return True, "equal (%d top-level entries)" % n
            diffs = {k: [b.get(k), a.get(k)] for k in (set(a) | set(b)) if b.get(k) != a.get(k)}
            return False, json.dumps(diffs, ensure_ascii=False)[:1200]
        return f

    su.t("matchesLevel matrix (5 levels + unknown + empty) vs public.js", REF, "exact booleans", cmp_map("matches"))
    su.t("isLogLevelEnabled matrix (configured level first) vs core.js", REF, "exact booleans", cmp_map("enabled"))
    su.t("json logger destination: pretty/compact, level filter, SGR stripping, console.info/error sink", REF,
         "payload strings and sinks equal real jsonLoggerDestination", cmp_map("json"))
    su.t("console logger destination line format (SKIP_FORMAT, labels, WARN/ERROR prefixes, level filter)", REF,
         "console.info/error args equal real console destination (timestamps normalized)", cmp_map("console"))
    su.t("node logger destination line format and newLine trailing newline to stdout/stderr", REF,
         "process.stdout/stderr write chunks equal real node destination (timestamps normalized)", cmp_map("node"))
    su.t("compose destination fans out writes in order and calls flush/close only on children exposing them", REF,
         "writes + flush + close calls match compose()", cmp_map("compose"))
    su.t("AstroLogger level gating, newLine flag and debug() non-destination behavior", REF,
         "identical writes emitted by real AstroLogger", cmp_map("loggerGating"))
    su.t("AstroIntegrationLogger fixed label, fork() relabel, and outer logger labels", REF,
         "identical writes emitted by real forkIntegrationLogger chain", cmp_map("integration"))
    su.t("normalizeLoggerConfig (string/URL/relative entrypoints, nested compose loggers, omitted config)", REF,
         "JS object structure equals normalizeLoggerConfig", cmp_map("norm"))
    su.t("loadLoggerDestination built-ins + custom .mjs user entrypoint + compose with user module", REF,
         "loaded destination write/flush/close outputs match real loadLoggerDestination", cmp_map("load"))

    def err_cmp(st):
        b, a = got(st), expected()
        ok = b["loadErr"] == a["loadErr"] and b["composeErr"] == a["composeErr"] and \
            a["loadErr"].get("name") == "UnableToLoadLogger"
        return ok, json.dumps({"loadErr": [b["loadErr"], a["loadErr"]], "composeErr": [b["composeErr"], a["composeErr"]]}, ensure_ascii=False)
    su.t("loadLoggerDestination failures throw UnableToLoadLogger with exact normalized path (outer compose path for child failure)", REF,
         "name UnableToLoadLogger and message identical", err_cmp)
    su.t("loadOrCreateNodeLogger with config.logger custom entrypoint/config, json config, broken-entrypoint fallback and default", REF,
         "emitted writes match loadOrCreateNodeLogger", cmp_map("orCreate"))

    return [su]
