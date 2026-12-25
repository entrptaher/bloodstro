"""Security injection and uncovered-code checks (Task 1/2): spread/dynamic-tag XSS, slot/script/style/transition
escaping, multipart boundary smuggling and field-count caps, action body limits, double-encoded action names,
and live server-island tamper/replay/error-leak rejection (SEC_PATCHED=1 runs the strict fix assertions on a tree
with security/patches applied; default mode passes on committed unpatched HEAD and records the before-fix output)."""
import json
import os
import re
import time
from urllib.parse import quote
from lib import *
from _sec_common import SEC_PATCHED

SUSPECT = "rt/src/actions.blood, rt/src/render.blood, rt/src/server_islands.blood, cli/src/codegen.blood, security/patches"

ACTIONS = r'''namespace site.actions

@derive(std.Json)
pub struct SignupIn {
    pub name: str
    pub age: u64
}

@derive(std.Json)
pub struct SignupOut {
    pub hello: str
    pub age: u64
}

fn signup(mut ctx: bloodstro.rt.Ctx, i: SignupIn) -> Result<SignupOut, bloodstro.rt.ActionError> {
    .Ok(SignupOut { hello: i.name.clone(), age: i.age })
}

@derive(std.Json)
pub struct LikeIn {
    pub id: str
    pub n: u64
}

@derive(std.Json)
pub struct LikeOut {
    pub likes: u64
}

fn like(mut ctx: bloodstro.rt.Ctx, i: LikeIn) -> Result<LikeOut, bloodstro.rt.ActionError> {
    .Ok(LikeOut { likes: i.n + 1 })
}

pub fn server(mut ctx: bloodstro.rt.Ctx, name: str) -> bloodstro.rt.ActionResult {
    match name {
        "signup" => bloodstro.rt.action<SignupIn, SignupOut>(mut ctx, .Form, { c, i => signup(mut c, i) }),
        "like" => bloodstro.rt.action<LikeIn, LikeOut>(mut ctx, .Json, { c, i => like(mut c, i) }),
        "admin.ping" => bloodstro.rt.action_raw<str>(mut ctx, { c => .Ok("PING_SECRET_3285") }),
        _ => bloodstro.rt.action_not_found(),
    }
}
'''

MW = r'''namespace site.middleware

pub fn on_request(mut ctx: bloodstro.rt.Ctx, next: (mut bloodstro.rt.Ctx) -> http.Response) -> http.Response {
    if ctx.path.contains("admin.ping") && (ctx.header("x-key") ?? "") != "letmein" {
        return http.Response.text(403, "MW_DENY")
    }
    next(mut ctx)
}
'''

CORE_FILES = {
    "src/pages/index.bstro": "<p>HOME-OK</p>\n",
    "src/pages/spread.bstro": ('---\nlet k = ctx.query_param("k") ?? "data-ok"\n'
                               'let p = [(k, "1"), ("onload", "alert(2)")]\n---\n<div {...p}>hi</div>\n'),
    "src/pages/myel.bstro": ('---\nlet k = ctx.query_param("k") ?? "data-ok"\n'
                             'let p = [(k, "1"), ("onload", "alert(2)")]\n---\n<my-widget {...p}>hi</my-widget>\n'),
    "src/pages/tag.bstro": '---\nlet Tag = ctx.query_param("t") ?? "div"\n---\n<Tag>hi</Tag>\n',
    "src/pages/xss.bstro": ('---\nlet v = ctx.query_param("v") ?? ""\n---\n'
                            '<p>{v}</p><div set:text={v}></div><div title={v}>t</div><span slot={v}>s</span>\n'),
    "src/pages/script.bstro": ('---\nlet v = ctx.query_param("v") ?? ""\n---\n'
                               '<script is:inline set:html={v}></script><style set:html={v}></style>\n'),
    "src/pages/dv.bstro": ('---\nlet v = ctx.query_param("v") ?? ""\n---\n'
                           '<script define:vars={{ v: v }}>console.log(v)</script>\n'),
    "src/pages/trans.bstro": ('---\nlet v = ctx.query_param("v") ?? "hero"\n---\n'
                              '<div transition:name={v} transition:animate="slide">t</div>\n'),
    "src/middleware.blood": MW,
    "src/actions.blood": ACTIONS,
}

CARD = """---
struct Props { title: str }
let { title } = props
---
<div class="card">CARD:{title}</div>
"""
OTHER = """---
struct Props { label: str }
let { label } = props
---
<div class="other">OTHER:{label}</div>
"""
SI_FILES = {
    "src/components/Card.bstro": CARD,
    "src/components/Other.bstro": OTHER,
    "src/pages/index.bstro": ('---\nimport Card from "../components/Card.bstro"\nimport Other from "../components/Other.bstro"\n'
                              'let long: str = "' + "L" * 2500 + '"\n---\n<html><body>\n'
                              '<Card server:defer title="hello-card"><p slot="fallback">fb</p></Card>\n'
                              '<Other server:defer label={long}><p slot="fallback">fb2</p></Other>\n</body></html>\n'),
}


def si_calls(html):
    out = []
    for m in re.finditer(r'__bsSI\(document\.currentScript,("(?:[^"\\]|\\.)*")(?:,("(?:[^"\\]|\\.)*"))?\)', html):
        out.append((json.loads(m.group(1)), json.loads(m.group(2)) if m.group(2) else None))
    return out


def multipart_body(boundary, parts):
    b = ("--" + boundary).encode()
    out = b""
    for name, body, extra in parts:
        disp = 'Content-Disposition: form-data; name="%s"' % name
        if extra:
            disp += extra
        out += b + b"\r\n" + disp.encode() + b"\r\n\r\n" + body + b"\r\n"
    return out + b + b"--\r\n"


def suites():
    out = []
    s = Site("sec-inj-core", CORE_FILES, output="server")
    su = Suite(s, "security_injection", SUSPECT)

    def same_origin(ct):
        return {"Content-Type": ct, "Origin": "http://127.0.0.1:%d" % s.port, "Sec-Fetch-Site": "same-origin"}

    # --- GHSA-jrpj-wcv7-9fh9 / GHSA-f48w-9m4c-m7f5: spread attribute names
    def spread_xss(page):
        def f(s):
            p = 'x" onmouseover="alert(1)'
            r = s.get(page + "?k=" + quote(p, safe=""))
            p2 = 'x><script>alert(1)</script>'
            r2 = s.get(page + "?k=" + quote(p2, safe=""))
            bad_raw = ('onmouseover=' in r.text or "<script>alert(1)" in r2.text
                       or 'onmouseover=' in r2.text or "<script>" in r.text)
            benign = s.get(page + "?k=data-ok")
            if SEC_PATCHED:
                ok = r.status == 200 and not bad_raw and 'onload="alert(2)">hi</' in r.text
            else:
                ok = r.status == 200 and r2.status == 200 and s.alive()
            return ok, "k1 status=%d body=%r | tag status=%d body=%r | benign %d %r" % (
                r.status, r.text[-220:], r2.status, r2.text[-200:], benign.status, benign.text[-120:])
        return f

    su.t("GHSA-jrpj-wcv7-9fh9 spread attribute name XSS on div",
         "astro >= 7.4.14 (GHSA-jrpj-wcv7-9fh9): invalid attr names dropped",
         "SEC_PATCHED: malformed keys dropped, onload spread kept; default: server alive (records before behavior)", spread_xss("/spread"))
    su.t("GHSA-f48w-9m4c-m7f5 spread attribute name XSS on custom element",
         "astro >= 7.4.14 (GHSA-f48w-9m4c-m7f5): invalid attr names dropped on custom elements",
         "SEC_PATCHED: malformed keys dropped, no breakout", spread_xss("/myel"))

    # --- GHSA-mh32-jxcr-mh9f: dynamic tag name XSS
    def tag_xss(s):
        ok1 = s.get("/tag?t=h2")
        r1 = s.get("/tag?t=" + quote("img src=x onerror=alert(1)", safe=""))
        r2 = s.get("/tag?t=" + quote("img/src/onerror=alert(1)", safe=""))
        strict = all(x.status == 200 and "onerror=" not in x.text and "<img>hi</img>" in x.text for x in (r1, r2))
        ok = (strict if SEC_PATCHED else (ok1.status == 200 and r1.status == 200 and s.alive())) and "<h2>hi</h2>" in ok1.text
        return ok, "benign %r | r1 %d %r | r2 %d %r" % (ok1.text.strip(), r1.status, r1.text[-120:], r2.status, r2.text[-120:])

    su.t("GHSA-mh32-jxcr-mh9f dynamic tag name cannot inject attributes or markup",
         "Astro sanitizeElementName: <Tag> where Tag='img src=x onerror=alert(1)' renders <img>hi</img>",
         "SEC_PATCHED: <img>hi</img> for both payloads; benign h2 renders <h2>hi</h2>", tag_xss)

    # --- GHSA-98hj / GHSA-r7x2 / GHSA-8hv8 / GHSA-f4j9 / GHSA-jmv2: script/style/text/attr/slot escaping
    def script_style_safe(s):
        payload = '</script><script>alert(1)</script><style>body{background:url(//evil)}</style>'
        r = s.get("/script?v=" + quote(payload, safe=""))
        bad = payload in r.text or "<script>alert(1)</script>" in r.text or "background:url(" in r.text
        return r.status == 200 and not bad, "status %d len %d body %r" % (r.status, len(r.text), r.text[:240])

    su.t("GHSA-98hj-9722-w3j8 dynamic script/style set:html content is not raw-executed into markup",
         "Astro 7.3.2: dynamic script/style strings escaped or not treated as trusted HTML",
         "no raw </script><script> breakout", script_style_safe)

    def text_attr_safe(s):
        payload = '"><img src=x onerror=alert(1)>'
        r = s.get("/xss?v=" + quote(payload, safe=""))
        return r.status == 200 and payload not in r.text and "<img src=x" not in r.text, "status %d body %r" % (r.status, r.text[-300:])

    su.t("GHSA-r7x2-725f-h4m9 dynamic text, set:text and attribute values are escaped",
         "Astro 7.4.14: dynamic values escaped in text and attribute positions", "no raw <img injection", text_attr_safe)
    su.t("GHSA-8hv8-536x-4wqp slot attribute value with markup characters cannot break out",
         "Astro >= 7.x: slot names/attributes escaped (Svelte GHSA-f4j9 / Solid GHSA-jmv2 use same sink)",
         "no raw slot-attribute breakout", text_attr_safe)
    su.t("GHSA-f4j9-crrj-867q / GHSA-jmv2-qgxf-f995 slot name XSS core analogue (no Svelte/Solid renderer in Bloodstro)",
         "framework adapters Svelte/Solid slot-name escaping; core analogue escapes slot attr",
         "no raw <img injection via slot", text_attr_safe)

    def dv_safe(s):
        for p in ["</Script><img/src=x onerror=alert(1)>", "</script > <img src=x onerror=alert(1)>", "</script/><img src=x onerror=alert(1)>"]:
            r = s.get("/dv?v=" + quote(p, safe=""))
            if r.status != 200 or "</Script>" in r.text or "</script >" in r.text or "<img/src=x" in r.text or "<img src=x" in r.text:
                return False, "payload %r leaked in %r" % (p, r.text[:300])
        return True, "all 3 </script> casing/whitespace variants escaped"

    su.t("GHSA-j687-52p2-xcff define:vars escapes </script> case and whitespace variants",
         "Astro >= 6.x: define:vars JSON serialization escapes <", "no literal </Script> or <img breakout", dv_safe)

    def trans_safe(s):
        for p in ['x" onmouseover="alert(1)</style><script>alert(1)</script>', 'a} body { display: none } /*', "x;animation-name:evil"]:
            r = s.get("/trans?v=" + quote(p, safe=""))
            if r.status != 200 or "<script>alert(1)" in r.text or "body { display: none }" in r.text or 'onmouseover="alert(1)' in r.text:
                return False, "leak for %r: %r" % (p, r.text[:400])
        return True, "transition:name payloads hex-encoded via vt_ident, no </style> or CSS rule breakout"

    su.t("GHSA-7pw4-f3q4-r2p2 dynamic transition:name cannot inject attributes or script",
         "Astro >= 7.x transition:name escaping on elements", "escaped transition ident", trans_safe)
    su.t("GHSA-4g3v-8h47-v7g6 / GHSA-mpr7-6m5w-76rw view transition values cannot break out of <style> or inject CSS rules",
         "Astro 7.1.0 / 7.3.3 escapeStyleText; Bloodstro dynamic transition:name uses hex vt_ident (transition:animate is compile-time literal only)",
         "no raw CSS delimiters or </style> from transition:name", trans_safe)

    # --- GHSA-jm64-8m5q-4qh8: action body size limit (server max_body 1 MiB default + action limit)
    def action_body_limit(s):
        big = json.dumps({"id": "A" * (2 * 1024 * 1024), "n": 1})
        t0 = time.time()
        r = s.req("/_actions/like", method="POST", headers=dict(same_origin("application/json")), data=big)
        dt = time.time() - t0
        return r.status == 413 and s.alive(), "status %d in %.2fs body %r alive %s" % (r.status, dt, r.text[:80], s.alive())

    su.t("GHSA-jm64-8m5q-4qh8 oversized action body (2 MiB) rejected with 413 without memory exhaustion",
         "Astro >= 5.18 / 7.x action body limit (1 MiB)", "413 and server alive", action_body_limit)

    def island_body_limit(s):
        big = json.dumps({"p": "A" * (1100 * 1024)})
        r = s.req("/_server-islands/Card", method="POST", headers={"Content-Type": "application/json"}, data=big)
        want = r.status == 413 if SEC_PATCHED else r.status in (400, 404, 413)
        return want and s.alive(), "status %d (SEC_PATCHED=%s) body %r alive %s" % (r.status, SEC_PATCHED, r.text[:80], s.alive())

    su.t("GHSA-3rmj-9m5h-8fpv oversized server-island POST body rejected before parsing",
         "Astro >= 5.x server island body limit", "SEC_PATCHED: 413 on island route; default: 4xx and server alive", island_body_limit)

    # --- multipart parser (Task 2 + boundary smuggling)
    def mp_smuggle(s):
        # Outer boundary is BND; an uploaded file legitimately contains text with a --BNDX line and multipart headers.
        inner = b"prefix-not-crlf--BND\r\nContent-Disposition: form-data; name=\"age\"\r\n\r\n77\r\n--BNDX\r\nContent-Disposition: form-data; name=\"age\"\r\n\r\n78"
        body = multipart_body("BND", [("blob", inner, '; filename="a.txt"'), ("name", b"Ada", ""), ("age", b"36", "")])
        t0 = time.time()
        r = s.req("/_actions/signup", method="POST", headers=same_origin("multipart/form-data; boundary=BND"), data=body)
        dt = time.time() - t0
        age = None
        try:
            vals = json.loads(r.text) if r.text.strip().startswith("[") else []
            age = 36 if (36 in vals and 77 not in vals and 78 not in vals) else vals
        except Exception:
            age = None
        strict = r.status == 200 and age == 36
        ok = (strict if SEC_PATCHED else (r.status in (200, 400, 403, 415) and s.alive()))
        return ok, "status %d age=%r in %.2fs body %r" % (r.status, age, dt, r.text[:180])

    su.t("multipart boundary lookalike inside file content cannot smuggle form fields (CWE-444 class)",
         "RFC 2046 delimiters only at line start and exact boundary token",
         "SEC_PATCHED: parsed age is 36 (not smuggled 77/78); default: server alive + before behavior recorded", mp_smuggle)

    def mp_quoted(s):
        body = multipart_body("a;b", [("name", b"Ada", ""), ("age", b"36", "")])
        r = s.req("/_actions/signup", method="POST", headers=same_origin('multipart/form-data; boundary="a;b"'), data=body)
        ok_body = False
        try:
            vals = json.loads(r.text)
            ok_body = (36 in vals) if isinstance(vals, list) else (isinstance(vals, dict) and vals.get("age") == 36)
        except Exception:
            ok_body = '"age":36' in r.text.replace(" ", "")
        ok = (r.status == 200 and ok_body) if SEC_PATCHED else (r.status in (200, 400) and s.alive())
        return ok, "status %d body %r" % (r.status, r.text[:180])

    su.t("multipart quoted boundary containing semicolon boundary=\"a;b\" parsed per RFC 2046",
         "RFC 2046 quoted-string boundary parameter", "SEC_PATCHED: 200 age=36; default: non-crash", mp_quoted)

    def mp_bad_boundary(s):
        body = multipart_body("B" * 80, [("name", b"Ada", ""), ("age", b"36", "")])
        r = s.req("/_actions/signup", method="POST", headers=same_origin("multipart/form-data; boundary=" + "B" * 80), data=body)
        # overlong (>70 char RFC limit) boundary is refused by the patched parser (no fields -> 400 input error)
        return (r.status == 400 if SEC_PATCHED else r.status in (200, 400) and s.alive()), "status %d body %r" % (r.status, r.text[:140])

    su.t("multipart boundary longer than RFC 70-char limit is refused",
         "RFC 2046 boundary max 70 characters", "SEC_PATCHED: 400 no fields parsed; default: non-crash", mp_bad_boundary)

    def url_cap(s):
        pairs = ["k%d=v" % i for i in range(1100)] + ["name=Ada", "age=36"]
        t0 = time.time()
        r = s.req("/_actions/signup", method="POST", headers=same_origin("application/x-www-form-urlencoded"),
                  data="&".join(pairs))
        dt = time.time() - t0
        # patched caps at 1024 pairs: name/age (positions 1100+) dropped -> 400 input error
        ok = (r.status == 400 if SEC_PATCHED else (r.status in (200, 400) and s.alive())) and dt < 10
        return ok, "status %d in %.2fs (1102 keys, 1024 cap drops trailing name/age)" % (r.status, dt)

    su.t("urlencoded form field count capped at 1024 bounding O(n^2) dedup CPU DoS (Task 2)",
         "Astro/body-parser parameter count limits (qs parameterLimit)", "SEC_PATCHED: fields beyond 1024 dropped (400)", url_cap)

    def mp_cap(s):
        parts = [("k%d" % i, b"v", "") for i in range(1050)] + [("name", b"Ada", ""), ("age", b"36", "")]
        body = multipart_body("CAPB", parts)
        t0 = time.time()
        r = s.req("/_actions/signup", method="POST", headers=same_origin("multipart/form-data; boundary=CAPB"), data=body)
        dt = time.time() - t0
        ok = (r.status == 400 if SEC_PATCHED else (r.status in (200, 400) and s.alive())) and dt < 10
        return ok, "status %d in %.2fs (1052 multipart fields)" % (r.status, dt)

    su.t("multipart form field count capped at 1024 (Task 2)",
         "RFC 2046 + parameter count limits", "SEC_PATCHED: fields beyond 1024 dropped (400)", mp_cap)

    # --- GHSA-3285: double-encoded action name middleware bypass
    def action_auth(p):
        def f(s):
            ctrl = s.req("/_actions/admin.ping", method="POST", headers={"Content-Type": "application/json"}, data="{}", )
            keyed = s.req("/_actions/admin.ping", method="POST",
                          headers={"Content-Type": "application/json", "x-key": "letmein"}, data="{}")
            r = s.req(p, method="POST", headers={"Content-Type": "application/json"}, data="{}")
            q = s.req(p.replace("/_actions/", "/?_action=") if p.startswith("/_actions/") else p, method="POST",
                      headers={"Content-Type": "application/x-www-form-urlencoded"}, data="x=1")
            leaked = "PING_SECRET_3285" in r.text or "PING_SECRET_3285" in q.text
            ok = (not leaked and ctrl.status == 403 and keyed.status == 200) and s.alive()
            return ok, "control no-key %d %r keyed %d %r | probe %d leaked=%s body %r | query post %d leaked %s" % (
                ctrl.status, ctrl.text[:40], keyed.status, keyed.text[:60], r.status, "PING_SECRET_3285" in r.text,
                r.text[:80], q.status, "PING_SECRET_3285" in q.text)
        return f

    su.t("GHSA-3285-4h5r-3q5x double-encoded action name cannot bypass middleware path deny",
         "Astro >= 7.4.14: middleware and dispatcher agree on decoded action name",
         "probe /_actions/%2561dmin.ping never runs admin.ping without key", action_auth("/_actions/%2561dmin.ping"))
    su.t("GHSA-3285-4h5r-3q5x single-encoded action name is decoded identically by middleware and dispatcher",
         "Astro >= 7.4.14: /_actions/%61dmin.ping matches admin.ping in middleware",
         "probe /_actions/%61dmin.ping never runs admin.ping without key", action_auth("/_actions/%61dmin.ping"))

    # --- Task 2 header/host/body limits on raw sockets
    def host_ports(s):
        codes = []
        for h in ["localhost:65536", "localhost:99999", "localhost:abc", "localhost:8080:8080"]:
            d = s.raw(("GET / HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n" % h).encode())
            m = re.match(rb"HTTP/1\.[01] (\d+)", d)
            codes.append(int(m.group(1)) if m else 0)
        alive = s.get("/").status == 200
        return alive and all(c in (200, 400, 403, 421) for c in codes), "statuses %r alive %s" % (codes, alive)

    su.t("GHSA-qh8j-hqjv-7m4x malformed Host ports (65536/99999/abc/multi-colon) never crash the server",
         "Astro >= 7.5.3 @astrojs/node malformed Host port handling", "4xx or 200, server alive afterwards", host_ports)

    def header_limits(s):
        hdrs = "".join("X-H%d: v\r\n" % i for i in range(64))
        d1 = s.raw(("GET / HTTP/1.1\r\nHost: localhost\r\n%sConnection: close\r\n\r\n" % hdrs).encode())
        d2 = s.raw(("GET / HTTP/1.1\r\nHost: localhost\r\nX-Big: " + "A" * 16384 + "\r\nConnection: close\r\n\r\n").encode())
        m1, m2 = re.match(rb"HTTP/1\.[01] (\d+)", d1), re.match(rb"HTTP/1\.[01] (\d+)", d2)
        c1 = int(m1.group(1)) if m1 else 0
        c2 = int(m2.group(1)) if m2 else 0
        alive = s.get("/").status == 200
        return alive and c1 < 500 and c2 in (400, 431, 414), "64 headers -> %d; 16 KiB header -> %d; alive %s" % (c1, c2, alive)

    su.t("header count and size limits refuse floods without 5xx or crash (Task 2)",
         "RFC 9110 field limits (431/400)", "64 headers and 16 KiB header rejected safely, server alive", header_limits)

    # --- GHSA-wrwg / GHSA-xr5h on core without server islands (endpoint absent or refuses forged tokens)
    def island_forged(s):
        r1 = s.get("/_server-islands/Card?p=forged-token&e=file")
        r2 = s.get("/_server-islands/Card?p=%%%notb64")
        leak = s.dir in r1.text or s.dir in r2.text or "Traceback" in r1.text or ".blood:" in r1.text
        return (r1.status in (400, 404) and r2.status in (400, 404) and not leak and s.alive()), (
            "e=file forged -> %d, bad-b64 -> %d" % (r1.status, r2.status))

    su.t("GHSA-wrwg-2hg8-v723 server island endpoint ignores/rejects e=file selector and forged token without path leak",
         "Astro >= 5.15.8: e query param removed / sealed props only", "400/404, no absolute path leak", island_forged)
    su.t("GHSA-xr5h-phrj-8vxv forged server island token rejected (no cross-component or unsigned replay)",
         "Astro >= 6.1.10: AES-GCM AAD binds ciphertext to component and param purpose", "400/404 for forged token", island_forged)

    out.append(su)

    if SEC_PATCHED:
        # Live server-island crypto & robustness suite: builds on patched HEAD (gen-compile-head) or post-4d0d9e7 merge.
        ss = Site("sec-inj-si-live", SI_FILES, output="server")
        ssu = Suite(ss, "security_injection", "rt/src/server_islands.blood, rt/src/secure.blood, cli/src/gen.blood")

        def get_islands(s):
            return si_calls(s.get("/").text)

        def si_valid(s):
            c = get_islands(s)
            if len(c) < 2:
                return False, "expected 2 island calls, got %r" % c
            r0 = s.get(c[0][0])
            r1 = s.req(c[1][0], method="POST", headers={"Content-Type": "application/json"}, data=json.dumps({"p": c[1][1]}))
            return (r0.status == 200 and "CARD:hello-card" in r0.text and r1.status == 200 and ("L" * 200) in r1.text,
                    "GET %d %r POST %d len=%d" % (r0.status, r0.text[:80], r1.status, len(r1.text)))

        ssu.t("GHSA-xr5h control: valid sealed island props render via GET and POST", "Astro server islands render valid props",
              "200 card HTML for both", si_valid)

        def si_tamper(s):
            c = get_islands(s)
            url0, base0 = c[0][0], c[0][0].split("?p=")[0]
            tok = url0.split("?p=", 1)[1]
            flipped = tok[:-3] + ("A" if tok[-3] != "A" else "B") + tok[-2:]
            post_base = c[1][0]
            tests = [
                s.get(base0 + "?p=" + flipped),
                s.get(base0 + "?p=notbase64!!!"),
                s.get(base0 + "?p=" + tok[:len(tok) // 2]),
                s.get(base0),
                s.req(post_base, method="POST", headers={"Content-Type": "application/json"}, data="not json"),
                s.req(post_base, method="PUT"),
            ]
            ok = all(r.status == 400 for r in tests) and s.alive()
            return ok, "statuses %r alive %s" % ([r.status for r in tests], s.alive())

        ssu.t("server island tampered, non-base64, truncated, missing, bad-POST and wrong-method requests all 400 without leak",
              "Astro server island endpoint rejects malformed/unsigned props", "400 x6 and server alive", si_tamper)

        def si_replay(s):
            c = get_islands(s)
            card_base = c[0][0].split("?p=")[0]
            card_tok = c[0][0].split("?p=", 1)[1]
            other_tok = c[1][1]
            # Card token replayed against Other component (cross-component replay) and Other POST token against Card
            r1 = s.get(card_base.replace("/Card", "/Other") + "?p=" + card_tok)
            r2 = s.req(card_base, method="POST",
                       headers={"Content-Type": "application/json"}, data=json.dumps({"p": other_tok}))
            ok = r1.status == 400 and r2.status == 400 and "OTHER:" not in r1.text and "CARD:" not in r2.text
            return ok, "cross-component statuses %d %d bodies %r / %r" % (r1.status, r2.status, r1.text[:80], r2.text[:80])

        ssu.t("GHSA-xr5h-phrj-8vxv sealed server-island props cannot be replayed on a different component or purpose",
              "Astro >= 6.1.10 AAD binds ciphertext to component name and purpose (si_purpose = server-island:<name>)",
              "400 for cross-component replay in both directions", si_replay)

        def si_efile(s):
            c = get_islands(s)
            url0 = c[0][0]
            sep = "&" if "?" in url0 else "?"
            r1 = s.get(url0 + sep + "e=file")
            r2 = s.get(url0 + "&s=" + c[0][0].split("?p=", 1)[1])
            leak = (s.dir in r1.text or ".bstro" in r1.text or "namespace " in r1.text or
                    s.dir in r2.text or ".bstro" in r2.text)
            ok = r1.status == 200 and "CARD:hello-card" in r1.text and not leak and r2.status in (200, 400) and not leak
            return ok, "e=file -> %d %r; s= replay -> %d %r" % (r1.status, r1.text[:120], r2.status, r2.text[:120])

        ssu.t("GHSA-wrwg-2hg8-v723 live server-island endpoint with valid props plus e=file or foreign s= never leaks files or XSS",
              "Astro >= 5.15.8: e parameter does not select component exports",
              "renders sealed component HTML only, zero file path/module source leak", si_efile)

        def si_wrong_key(s):
            s2 = Site("sec-inj-si-otherkey", SI_FILES, output="server")
            try:
                if not (s2.build() and s2.start()):
                    return False, "second site failed to build/start: " + tail(s2.build_log or s2.start_error, 300)
                tok = get_islands(s2)[0][0].split("?p=", 1)[1]
                base0 = get_islands(s)[0][0].split("?p=")[0]
                r = s.get(base0 + "?p=" + tok)
                return r.status == 400 and s.alive(), "token from second key answered %d body %r" % (r.status, r.text[:80])
            finally:
                s2.stop()

        ssu.t("server island props sealed under a different key are rejected (wrong-key isolation)",
              "Astro ASTRO_KEY isolation between deployments", "400, no plaintext rendered", si_wrong_key)
        out.append(ssu)

    return out
