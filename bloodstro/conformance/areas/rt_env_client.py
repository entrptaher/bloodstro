"""rt: L68 `astro:env/client` public env client module for bundled scripts and server-only `astro:env/server` import
refusal in client scripts, diffed against Astro 7.5.3 build output and Vite plugin error text. Browser evaluation of
the classic scripts is emulated by executing the emitted scripts in order in Node on a fresh globalThis."""
import json, os, re, shutil, subprocess
from lib import *

REF = ("astro:env/client (env-field schema context 'client', access 'public'); astro/dist/env/vite-plugin-env.js "
       "ServerOnlyModule: The \"astro:env/server\" module is only available server-side.")

SERVER_MSG = 'The "astro:env/server" module is only available server-side.'

SCHEMA_A = """import { envField } from 'astro/config';
export default { output: 'static', devToolbar: { enabled: false }, env: { schema: {
  SITE_NAME: envField.string({ context: 'client', access: 'public', default: 'Notes' }),
  PUB_NUM: envField.number({ context: 'client', access: 'public', int: true, default: 7 }),
  PUB_FLAG: envField.boolean({ context: 'client', access: 'public', default: true }),
  SERVER_PUB: envField.string({ context: 'server', access: 'public', default: 'srv-pub-only-value' }),
  SECRET_KEY: envField.string({ context: 'server', access: 'secret', default: 'secret-val-xyz' }),
} } };
"""

SCHEMA_B = """        env_schema: [
            bloodstro.rt.env.Field { name: "SITE_NAME", context: "client", default: .Some("Notes") },
            bloodstro.rt.env.Field { name: "PUB_NUM", kind: .Int, context: "client", default: .Some("7") },
            bloodstro.rt.env.Field { name: "PUB_FLAG", kind: .Bool, context: "client", default: .Some("true") },
            bloodstro.rt.env.Field { name: "SERVER_PUB", context: "server", default: .Some("srv-pub-only-value") },
            bloodstro.rt.env.Field { name: "SECRET_KEY", access: "secret", default: .Some("secret-val-xyz") },
        ]
"""

PAGE_B = """---
---
<h1>ok</h1>
<p id="tpl">{ctx.env_str("SITE_NAME") ?? "none"}|{ctx.env_str("SERVER_PUB") ?? "none"}</p>
<script>
import { SITE_NAME, PUB_NUM, PUB_FLAG } from "astro:env/client";
globalThis.__clientOut = [SITE_NAME, PUB_NUM, PUB_FLAG].join("|");
</script>
"""

PAGE_A = """---
import { SERVER_PUB } from 'astro:env/server';
import { SITE_NAME } from 'astro:env/client';
---
<h1>ok</h1>
<p id="tpl">{SITE_NAME}|{SERVER_PUB}</p>
<script>
import { SITE_NAME, PUB_NUM, PUB_FLAG } from 'astro:env/client';
globalThis.__clientOut = [SITE_NAME, PUB_NUM, PUB_FLAG].join('|');
</script>
"""


def bad_page(imp_names):
    return """---
---
<h1>bad</h1>
<script>
import { %s } from "astro:env/server";
globalThis.__bad = String(%s);
</script>
""" % (", ".join(imp_names), ", ".join("String(%s)" % n for n in imp_names))


BAD_A = """---
---
<script>
import { SERVER_PUB, SECRET_KEY } from 'astro:env/server';
globalThis.__bad = String(SERVER_PUB) + String(SECRET_KEY);
</script>
"""


def run_scripts_node(name, scripts):
    path = os.path.join(TMP, "rt-env-client-%s-%d.mjs" % (name, os.getpid()))
    open(path, "w").write("\n;\n".join(scripts) + "\nconsole.log(JSON.stringify(globalThis.__clientOut));\n")
    try:
        r = subprocess.run(["node", path], cwd=os.path.dirname(path), env=ENV, capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return None, "node failed: " + r.stderr[-300:]
        return json.loads(r.stdout.strip().split("\n")[-1]), "ok"
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def astro_dir_for(name):
    return os.path.join(TMP, "astro-" + name)


def build_astro(name, page):
    d = astro_dir_for(name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src/pages"), exist_ok=True)
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write(SCHEMA_A)
    open(os.path.join(d, "src/pages/index.astro"), "w").write(page)
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=600)
    return d, r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def astro_scripts(d):
    html = open(os.path.join(d, "dist/index.html")).read()
    out = []
    for attrs, body in re.findall(r"<script([^>]*)>(.*?)</script>", html, re.S):
        m = re.search(r'src="([^"]+)"', attrs)
        if m:
            p = os.path.join(d, "dist", m.group(1).lstrip("/"))
            out.append(open(p).read())
        elif body.strip():
            out.append(body)
    return html, out


def clean_astro(d):
    shutil.rmtree(d, ignore_errors=True)


def suites():
    s = Site("rt-env-client", {"src/pages/index.bstro": PAGE_B}, output="server", config_extra=SCHEMA_B)
    su = Suite(s, "rt_env_client", "cli/src/jsbundle.blood ENV_CLIENT_KEY, gen.blood env-client.js")

    def env_script(s):
        html = s.req("/").text
        m = re.search(r'<script src="([^"]*env-client\.js)"', html)
        if not m:
            return None, "env-client.js script tag missing in " + html
        r = s.req(m.group(1))
        body = r.text
        ok = (r.status == 200 and "SITE_NAME" in body and "Notes" in body and "PUB_NUM" in body and "PUB_FLAG" in body
              and "SERVER_PUB" not in body and "srv-pub-only-value" not in body
              and "SECRET_KEY" not in body and "secret-val-xyz" not in body
              and "text/javascript" in (r.h("content-type") or ""))
        return (body if ok else None), "status=%d body=%r ct=%r" % (r.status, body, r.h("content-type"))
    su.t("env-client.js serves only client-public fields (typed numbers/bools/strings, no server or secret values)",
         REF, "200 JS with SITE_NAME/PUB_NUM/PUB_FLAG only", lambda s: (env_script(s)[0] is not None, env_script(s)[1]))

    def client_out(s):
        body, info = env_script(s)
        if body is None:
            return False, info
        html = s.req("/").text
        scripts = [body]
        for src in re.findall(r'<script[^>]*src="([^"]+)"', html):
            if src.endswith("env-client.js"):
                continue
            r = s.req(src)
            if r.status != 200:
                return False, "bundle fetch failed %s %d" % (src, r.status)
            scripts.append(r.text)
            if "srv-pub-only-value" in r.text or "secret-val-xyz" in r.text:
                return False, "server/secret value leaked into client bundle " + src
        bval, binfo = run_scripts_node("blood", scripts)

        ad, aok, alog = build_astro("rt-env-client-good", PAGE_A)
        try:
            if not aok:
                return False, "Astro build failed: " + tail(alog, 300)
            ahtml, ascripts = astro_scripts(ad)
            aval, ainfo = run_scripts_node("astro", ascripts)
        finally:
            clean_astro(ad)
        expected = "Notes|7|true"
        ok = bval == expected and aval == expected and bval == aval
        return ok, "blood=%r (%s) astro=%r (%s)" % (bval, binfo, aval, ainfo)
    su.t("astro:env/client imports in client scripts produce the same runtime values as Astro's bundled client module",
         REF, "Notes|7|true from both script executions", client_out)

    def template_and_frozen(s):
        r = s.req("/")
        m = re.search(r'<p id="tpl">([^<]*)</p>', r.text)
        before = m.group(1) if m else None
        ENV["SITE_NAME"] = "RuntimeOverrideName"
        try:
            s.stop()
            started = s.start()
            env_after = s.req("/_bs/env-client.js").text if started else ""
            r2 = s.req("/")
            m2 = re.search(r'<p id="tpl">([^<]*)</p>', r2.text)
            after = m2.group(1) if m2 else None
        finally:
            ENV.pop("SITE_NAME", None)
        ok = before == "Notes|srv-pub-only-value" and after == "Notes|srv-pub-only-value" and "RuntimeOverrideName" not in env_after
        return ok, "before=%r after=%r env_has_runtime=%s" % (before, after, "RuntimeOverrideName" in env_after)
    su.t("client-public values freeze at build like server-public ones and coexist with template ctx.env_*",
         REF, "Notes|srv-pub-only-value before and after restart with changed runtime env", template_and_frozen)

    def bad_server_import(s):
        from concurrent.futures import ThreadPoolExecutor
        sites = [
            Site("rt-env-client-bad-srv", {"src/pages/index.bstro": bad_page(["SERVER_PUB"])}, output="server", config_extra=SCHEMA_B),
            Site("rt-env-client-bad-sec", {"src/pages/index.bstro": bad_page(["SECRET_KEY"])}, output="server", config_extra=SCHEMA_B),
        ]
        with ThreadPoolExecutor(2) as ex:
            oks = list(ex.map(lambda st: st.build(), sites))
        blogs = [st.build_log for st in sites]
        for st in sites:
            shutil.rmtree(st.dir, ignore_errors=True)
        ad, aok, alog = build_astro("rt-env-client-bad", BAD_A)
        clean_astro(ad)
        b_rej = [not ok and SERVER_MSG in lg for ok, lg in zip(oks, blogs)]
        a_rej = (not aok) and SERVER_MSG in alog and "ServerOnlyModule" in alog
        return all(b_rej) and a_rej, "blood rej=%s astro rej=%s (%s)" % (b_rej, a_rej, alog[-200:])
    su.t("importing astro:env/server in a client script fails build with Astro's ServerOnlyModule message",
         REF, "both fail with 'The \"astro:env/server\" module is only available server-side.'", bad_server_import)
    return [su]
