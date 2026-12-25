"""rt: ctx.cookies set/delete, security.checkOrigin, max body size, CSP, client address, HOST/PORT, logger."""
import os, signal, socket, subprocess, time
from lib import *

C = "docs.astro.build/en/reference/api-reference/#cookies"
SEC = "docs.astro.build/en/reference/configuration-reference/#securitycheckorigin"


def ep(ns, body):
    return "namespace site.%s\n\npub const prerender: bool = false\n\n%s\n" % (ns, body)


FILES = {
    "src/pages/api/cookies.blood": ep("api.cookies", (
        "pub fn get(mut ctx: bloodstro.rt.Ctx) -> http.Response {\n"
        "    let before = ctx.cookie(\"old\") ?? \"none\"\n"
        "    let ok = ctx.set_cookie(\"a\", \"1 2\", bloodstro.rt.cookies.CookieOptions { http_only: true, secure: true, same_site: .Some(\"lax\"), max_age: .Some(60) })\n"
        "    let bad = ctx.set_cookie(\"b;x\", \"1\", bloodstro.rt.cookies.CookieOptions {})\n"
        "    let _ = ctx.set_cookie(\"b\", \"2\", bloodstro.rt.cookies.CookieOptions { path: .Some(\"/api\") })\n"
        "    let _ = ctx.delete_cookie(\"old\", \"/\")\n"
        '    http.Response.text(200, "before=$before ok=$ok bad=$bad a=${ctx.cookie("a") ?? "-"} old=${ctx.cookie("old") ?? "-"}")\n}\n')),
    "src/pages/api/post.blood": ep("api.post", (
        "pub fn post(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
        "    http.Response.text(200, \"got=${ctx.body_text().len()}\")\n}\n")),
    "src/pages/api/who.blood": ep("api.who", (
        "pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {\n"
        "    http.Response.text(200, \"ip=${ctx.client_address() ?? \"unknown\"}\")\n}\n")),
    "src/pages/index.bstro": "---\nexport prerender = false\n---\n<html><head><title>x</title><script is:inline>var a = 1;</script><style is:inline>p{color:red}</style></head><body><p>hi</p></body></html>\n",
    "src/pages/static.bstro": "---\nexport prerender = true\n---\n<html><head><title>s</title><script is:inline>var s = 2;</script></head><body><p>static</p></body></html>\n",
}

FORM = {"Content-Type": "application/x-www-form-urlencoded"}


def suites():
    out = []
    s = Site("rt-server", FILES, output="server")
    su = Suite(s, "rt_server", "rt/src/gate.blood, rt/src/ctx.blood")

    def cookies(s):
        r = s.req("/api/cookies", headers={"Cookie": "old=gone"})
        sc = [l for l in r.raw_head.split("\r\n") if l.lower().startswith("set-cookie")]
        ok = (r.status == 200 and r.text == "before=gone ok=true bad=false a=1 2 old=-"
              and any(l == "Set-Cookie: a=1%202; Path=/; Max-Age=60; HttpOnly; Secure; SameSite=Lax" for l in sc))
        ok = ok and any(l == "Set-Cookie: b=2; Path=/api" for l in sc)
        ok = ok and any(l.startswith("Set-Cookie: old=; Path=/; Max-Age=0") and "1970" in l for l in sc)
        ok = ok and len(sc) == 3
        return ok, "status %d body %r set-cookie %r" % (r.status, r.text, sc)
    su.t("ctx.set_cookie / delete_cookie: one Set-Cookie per cookie, attributes, invalid name rejected, reads see writes", C,
         "3 Set-Cookie lines (a with HttpOnly/Secure/SameSite/Max-Age, b path, old expired)", cookies)

    def origin(hdrs, want, path="/api/post", method="POST", data="a=1"):
        def f(s):
            r = s.req(path, method=method, headers=hdrs, data=data)
            return r.status == want, "status %d body %r" % (r.status, r.text[:80])
        return f
    # @astrojs/node builds the request URL with localhost:<port> unless security.allowedDomains trusts the Host
    base = "http://localhost:%d" % s.port
    su.t("cross-origin form POST (Origin differs) answers 403", SEC, "403 Cross-site POST form submissions are forbidden",
         origin(dict(FORM, Origin="http://evil.test"), 403))
    su.t("403 body names the method", SEC, "body text", lambda s: (lambda r: (r.status == 403 and r.text == "Cross-site POST form submissions are forbidden", r.text))(s.req("/api/post", method="POST", headers=dict(FORM, Origin="http://evil.test"), data="a=1")))
    su.t("same-origin form POST is accepted (Origin equals the request URL origin, http://localhost:<port>)", SEC, "200", origin(dict(FORM, Origin=base), 200))
    su.t("Origin from the Host header alone (127.0.0.1) is not the URL origin without allowedDomains: 403", SEC + " + astro/dist/core/app/node.js createRequest", "403",
         origin(dict(FORM, Origin="http://127.0.0.1:%d" % s.port), 403))
    su.t("form POST without Origin is accepted (Astro compares only when Origin is present)", SEC, "200", origin(FORM, 200))
    su.t("Sec-Fetch-Site: cross-site is refused even with a matching Origin", SEC, "403", origin(dict(FORM, **{"Sec-Fetch-Site": "cross-site", "Origin": base}), 403))
    su.t("Sec-Fetch-Site: same-origin wins over a foreign Origin", SEC, "200", origin(dict(FORM, **{"Sec-Fetch-Site": "same-origin", "Origin": "http://evil.test"}), 200))
    su.t("JSON POST from another origin is not a form request (CORS preflight protects it): accepted", SEC, "200",
         origin({"Content-Type": "application/json", "Origin": "http://evil.test"}, 200, data="{}"))
    su.t("multipart and text/plain forms are checked too", SEC, "403 for both", lambda s: (lambda a, b: (a.status == 403 and b.status == 403, (a.status, b.status)))(
        s.req("/api/post", method="POST", headers={"Content-Type": "multipart/form-data; boundary=x", "Origin": "http://evil.test"}, data="x"),
        s.req("/api/post", method="POST", headers={"Content-Type": "text/plain", "Origin": "http://evil.test"}, data="x")))
    su.t("GET with a foreign Origin is never refused", SEC, "200", origin({"Origin": "http://evil.test"}, 200, path="/api/who", method="GET", data=None))
    su.t("client_address is None without trust_proxy even when X-Forwarded-For is sent", "@astrojs/node: forwarded headers need trusted hosts", "ip=unknown",
         lambda s: (lambda r: (r.text == "ip=unknown", r.text))(s.req("/api/who", headers={"X-Forwarded-For": "9.9.9.9"})))
    out.append(su)

    s2 = Site("rt-server-open", FILES, output="server", config_extra="        check_origin: false\n        trust_proxy: true\n        max_body_bytes: 200")
    s2.files = dict(FILES)
    su2 = Suite(s2, "rt_server", "rt/src/gate.blood")
    su2.t("check_origin: false lets a cross-origin form POST through", SEC, "200", lambda s: (lambda r: (r.status == 200, r.status))(s.req("/api/post", method="POST", headers=dict(FORM, Origin="http://evil.test"), data="a=1")))
    su2.t("trust_proxy: client_address is the first X-Forwarded-For entry", "docs.astro.build/en/reference/api-reference/#clientaddress", "ip=1.2.3.4",
          lambda s: (lambda r: (r.text == "ip=1.2.3.4", r.text))(s.req("/api/who", headers={"X-Forwarded-For": "1.2.3.4, 10.0.0.1"})))
    su2.t("trust_proxy: X-Real-IP is the fallback", "same", "ip=5.6.7.8",
          lambda s: (lambda r: (r.text == "ip=5.6.7.8", r.text))(s.req("/api/who", headers={"X-Real-IP": "5.6.7.8"})))
    su2.t("max_body_bytes: a body above the limit answers 413", "@astrojs/node bodySizeLimit", "413",
          lambda s: (lambda r: (r.status == 413, r.status))(s.req("/api/post", method="POST", headers={"Content-Type": "application/json"}, data="x" * 300)))
    su2.t("max_body_bytes: a body within the limit is read", "same", "got=100",
          lambda s: (lambda r: (r.status == 200 and r.text == "got=100", r.text))(s.req("/api/post", method="POST", headers={"Content-Type": "application/json"}, data="x" * 100)))
    out.append(su2)

    s5 = Site("rt-server-headers", FILES, output="server", config_extra='        server_headers: [("X-Dev-Header", "on"), ("Cache-Control", "no-store")]')
    su5 = Suite(s5, "rt_server", "rt/src/server.blood server_header_lines, State.fast; rt/src/gate.blood seal")
    SH = "docs.astro.build/en/reference/configuration-reference/#serverheaders"
    def sh(path):
        def f(s):
            r = s.req(path)
            return r.status == 200 and r.h("x-dev-header") == "on", "status %d x-dev-header %r" % (r.status, r.h("x-dev-header"))
        return f
    su5.t("server.headers on an on-demand page (preview)", SH, "X-Dev-Header: on", sh("/"))
    su5.t("server.headers on a prerendered file (preview)", SH, "X-Dev-Header: on", sh("/static/"))
    su5.t("server.headers on an endpoint (preview)", SH, "X-Dev-Header: on", sh("/api/who"))
    su5.t("allowedHosts: a foreign Host gets 403 in preview (Vite's message)", "docs.astro.build/en/reference/configuration-reference/#serverallowedhosts",
          "403 Blocked request", lambda s: (lambda r: (r.status == 403 and "Blocked request" in r.text, "%d %r" % (r.status, r.text[:80])))(s.req("/", headers={"Host": "evil.test"})))
    def blocked(path, **kw):
        return lambda s: (lambda r: (r.status == 403 and "Blocked request" in r.text, "%d %r" % (r.status, r.text[:60])))(s.req(path, headers={"Host": "evil.test"}, **kw))
    su5.t("allowedHosts: a foreign Host is refused on the reserved /_image route too (ZERO-GAPS #47)", "docs.astro.build/en/reference/configuration-reference/#serverallowedhosts",
          "403 Blocked request", blocked("/_image"))
    su5.t("allowedHosts: a foreign Host is refused on an on-demand page and an endpoint", "same",
          "403 Blocked request", lambda s: (lambda a, b: (a[0] and b[0], a[1] + " / " + b[1]))(blocked("/")(s), blocked("/api/who")(s)))
    out.append(su5)

    s3 = Site("rt-server-csp", FILES, output="server", config_extra="        csp: .Some(bloodstro.rt.security.Csp.strict())")
    su3 = Suite(s3, "rt_server", "rt/src/gate.blood, rt/src/server.blood")

    def csp_header(s):
        r = s.req("/")
        h = r.h("content-security-policy")
        import base64, hashlib
        want = "'sha256-" + base64.b64encode(hashlib.sha256(b"var a = 1;").digest()).decode() + "'"
        wants = "'sha256-" + base64.b64encode(hashlib.sha256(b"p{color:red}").digest()).decode() + "'"
        return want in h and wants in h and "default-src" in h, "header %r" % h[:300]
    su3.t("csp: on-demand page gets Content-Security-Policy with the sha256 of its inline script and style", "docs.astro.build/en/reference/configuration-reference/#securitycsp",
          "header has both hashes", csp_header)

    def csp_meta(s):
        b = s.file("dist/client/static/index.html") or b""
        import base64, hashlib
        want = "sha256-" + base64.b64encode(hashlib.sha256(b"var s = 2;").digest()).decode()
        return b"http-equiv=\"content-security-policy\"" in b and want.encode() in b, "file %r" % b[:400]
    su3.t("csp: prerendered page carries the policy in a <meta http-equiv> with the script hash", "same", "meta tag in dist/client/static/index.html", csp_meta)
    out.append(su3)

    # server started by hand: HOST/PORT environment and the request logger
    s4 = Site("rt-server-env", FILES, output="server")
    su4 = Suite(s4, "rt_server", "rt/src/supervisor.blood")
    port_env = fixed_port("rt_server", 0)

    def spawn(s, env_extra, args):
        env = dict(ENV, **env_extra)
        logp = os.path.join(s.dir, "manual.log")
        lf = open(logp, "w")
        p = subprocess.Popen([os.path.join(s.dir, "dist/server"), "--client", os.path.join(s.dir, "dist/client")] + args,
                             cwd=s.dir, env=env, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        return p, logp

    def wait_port(port):
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        return False

    def kill(p):
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except Exception:
            pass
        try:
            p.wait(5)
        except Exception:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except Exception:
                pass
        # the workers may still drain on port_env after the supervisor exits: the next check must not reach them
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port_env), timeout=0.2).close()
                time.sleep(0.1)
            except OSError:
                break

    def env_port(s):
        p, _ = spawn(s, {"PORT": str(port_env), "HOST": "127.0.0.1"}, ["--shards", "1"])
        try:
            up = wait_port(port_env)
            body = ""
            if up:
                import urllib.request
                body = urllib.request.urlopen("http://127.0.0.1:%d/api/who" % port_env, timeout=5).read().decode()
            return up and body.startswith("ip="), "listening on PORT env: %s body %r" % (up, body)
        finally:
            kill(p)
    su4.t("PORT and HOST environment variables choose the listen address of the server binary", "@astrojs/node standalone: HOST, PORT", "server answers on $PORT", env_port)

    def other_cwd(s):
        # no --client: the binary finds dist/client next to itself, whatever the working directory
        elsewhere = os.path.join(s.dir, "elsewhere")
        os.makedirs(elsewhere, exist_ok=True)
        env = dict(ENV, PORT=str(port_env))
        logp = os.path.join(s.dir, "cwd.log")
        p = subprocess.Popen([os.path.join(s.dir, "dist/server"), "--shards", "1"], cwd=elsewhere, env=env,
                             stdout=open(logp, "w"), stderr=subprocess.STDOUT, start_new_session=True)
        try:
            if not wait_port(port_env):
                return False, "no listener: %s" % open(logp).read()[-200:]
            import urllib.request
            try:
                body = urllib.request.urlopen("http://127.0.0.1:%d/static/" % port_env, timeout=5).read().decode()
            except Exception as e:
                body = "error %r" % e
            return "static" in body, "prerendered /static from another cwd: %r" % body[:120]
        finally:
            kill(p)
    su4.t("dist/server started from another directory without --client serves dist/client (Astro entry.mjs finds ../client)",
          "@astrojs/node standalone: node ./dist/server/entry.mjs from any cwd", "prerendered page served", other_cwd)

    def flag_wins(s):
        p, _ = spawn(s, {"PORT": str(port_env)}, ["--shards", "1", "--port", str(port_env - 1)])
        try:
            a, b = wait_port(port_env - 1), False
            try:
                socket.create_connection(("127.0.0.1", port_env), timeout=0.3).close()
                b = True
            except OSError:
                pass
            return a and not b, "flag port up=%s env port up=%s" % (a, b)
        finally:
            kill(p)
    su4.t("--port beats the PORT environment variable", "node adapter / CLI precedence", "listens on --port only", flag_wins)

    def logger(flag, want_line):
        def f(s):
            p, lp = spawn(s, {"PORT": str(port_env)}, ["--shards", "1"] + flag)
            try:
                if not wait_port(port_env):
                    return False, "no listener"
                import urllib.request
                for _ in range(20):
                    try:
                        urllib.request.urlopen("http://127.0.0.1:%d/?x=1" % port_env, timeout=5).read()
                        break
                    except OSError:
                        time.sleep(0.3)
                time.sleep(0.4)
                log = open(lp).read()
                has = "[200] /?x=1" in log
                return has == want_line, "log %r" % log[-300:]
            finally:
                kill(p)
        return f
    su4.t("--verbose prints one line per request: `HH:MM:SS [200] /path?query Nms`", "astro logger (info level request lines)", "line present", logger(["--verbose"], True))
    su4.t("default level prints no request lines on a production server", "astro logger", "no request line", logger([], False))
    su4.t("--silent prints no request lines", "astro --silent", "no request line", logger(["--silent"], False))
    out.append(su4)
    return out
