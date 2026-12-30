"""rt: astro:env (typed env schema), diffed against Astro 7.5.3 builds and a live @astrojs/node server with the same
schema: the build error for invalid variables, which variables a build validates (validateSecrets), the values a
page reads, public values frozen at build while secrets come from the server's process environment."""
import os, re, shutil, socket, subprocess, signal, time
from lib import *

DOC = "docs.astro.build/en/guides/environment-variables/#type-safe-environment-variables"
ASTRO_PORT = int(os.environ.get("RT_ASTRO_PORT") or fixed_port(__name__, 0))

ASTRO_SCHEMA = """{
  API_URL: envField.string({ context: 'server', access: 'public', url: true }),
  PORT: envField.number({ context: 'server', access: 'public', int: true, default: 3000 }),
  RATIO: envField.number({ context: 'server', access: 'public', optional: true, max: 1 }),
  MODE: envField.enum({ context: 'server', access: 'public', values: ['dev', 'prod'] }),
  FLAG: envField.boolean({ context: 'server', access: 'public', optional: true }),
  CODE: envField.string({ context: 'server', access: 'public', optional: true, length: 4, startsWith: 'x' }),
  SITE_NAME: envField.string({ context: 'client', access: 'public', default: 'Notes' }),
  SECRET_KEY: envField.string({ context: 'server', access: 'secret', min: 8 }),
}"""

BLOOD_SCHEMA = ("        env_schema: [\n"
                "            bloodstro.rt.env.Field { name: \"API_URL\", url: true },\n"
                "            bloodstro.rt.env.Field { name: \"PORT\", kind: .Int, default: .Some(\"3000\") },\n"
                "            bloodstro.rt.env.Field { name: \"RATIO\", kind: .Num, optional: true, max: .Some(1.0) },\n"
                "            bloodstro.rt.env.Field { name: \"MODE\", kind: .Enum, values: [\"dev\", \"prod\"] },\n"
                "            bloodstro.rt.env.Field { name: \"FLAG\", kind: .Bool, optional: true },\n"
                "            bloodstro.rt.env.Field { name: \"CODE\", optional: true, length: .Some(4), starts_with: .Some(\"x\") },\n"
                "            bloodstro.rt.env.Field { name: \"SITE_NAME\", context: \"client\", default: .Some(\"Notes\") },\n"
                "            bloodstro.rt.env.Field { name: \"SECRET_KEY\", access: \"secret\", min: .Some(8.0) },\n"
                "        ]")

ASTRO_EP = """import { API_URL, PORT, RATIO, MODE, FLAG, CODE, SECRET_KEY, getSecret } from 'astro:env/server';
import { SITE_NAME } from 'astro:env/client';
export const prerender = false;
export const GET = () => new Response([
  `API_URL=${API_URL}`, `PORT=${PORT}`, `RATIO=${RATIO}`, `MODE=${MODE}`, `FLAG=${FLAG}`, `CODE=${CODE}`,
  `SITE_NAME=${SITE_NAME}`, `SECRET_KEY=${SECRET_KEY}`, `OTHER=${getSecret('OTHER_VAR')}`].join('\\n'));
"""

BLOOD_EP = """namespace site.api.env

pub const prerender: bool = false

fn s(v: Option<str>) -> str { match v { .Some(x) => x.clone(), .None => "undefined" } }

pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    let port: str = match ctx.env_int("PORT") { .Some(n) => "$n", .None => "undefined" }
    let ratio: str = match ctx.env_num("RATIO") { .Some(n) => "$n", .None => "undefined" }
    let flag: str = match ctx.env_bool("FLAG") { .Some(b) => if b { "true" } else { "false" }, .None => "undefined" }
    let lines: Vec<str> = ["API_URL=${s(ctx.env_str("API_URL"))}", "PORT=$port", "RATIO=$ratio", "MODE=${s(ctx.env_str("MODE"))}",
        "FLAG=$flag", "CODE=${s(ctx.env_str("CODE"))}", "SITE_NAME=${s(ctx.env_str("SITE_NAME"))}",
        "SECRET_KEY=${s(ctx.env_str("SECRET_KEY"))}", "OTHER=${s(ctx.get_secret("OTHER_VAR"))}"]
    http.Response.text(200, std.text.join(lines, "\\n"))
}
"""

LIVE_EP = """namespace site.api.live
pub const prerender: bool = false
pub fn get(ctx: bloodstro.rt.Ctx) -> http.Response {
    http.Response.text(200, "alive")
}
"""

GOOD_ENV = "API_URL=https://api.test/v1\nRATIO=0.25\nMODE=prod\nFLAG=true\nCODE=xabc\nSECRET_KEY=from-file-secret\n"
# every kind of failure Astro reports, plus a missing secret (not validated without validateSecrets)
BAD_ENV = "API_URL=not a url\nPORT=80.5\nRATIO=abc\nMODE=stage\nFLAG=yes\nCODE=yz\n"


class Proj:
    """One Astro project and one Bloodstro project with the same schema and .env file."""

    def __init__(self, name, env_text, validate_secrets=False):
        self.name, self.env_text, self.vs = name, env_text, validate_secrets
        self.adir = os.path.join(TMP, "astro-" + name)
        extra = BLOOD_SCHEMA + ("\n        env_validate_secrets: true" if validate_secrets else "")
        self.site = Site(name, {"src/pages/api/env.blood": BLOOD_EP, "src/pages/api/live.blood": LIVE_EP, ".env": env_text}, output="server", config_extra=extra)

    def build_astro(self):
        shutil.rmtree(self.adir, ignore_errors=True)
        os.makedirs(os.path.join(self.adir, "src", "pages", "api"))
        link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(self.adir, "node_modules"))
        open(os.path.join(self.adir, "package.json"), "w").write('{"name":"twin","type":"module"}')
        open(os.path.join(self.adir, ".env"), "w").write(self.env_text)
        open(os.path.join(self.adir, "astro.config.mjs"), "w").write(
            "import node from '@astrojs/node';\nimport { envField } from 'astro/config';\n"
            "export default { site: 'https://fixture.test', output: 'server', adapter: node({ mode: 'standalone' }), "
            "devToolbar: { enabled: false }, env: { schema: %s, validateSecrets: %s } };\n" % (ASTRO_SCHEMA, "true" if self.vs else "false"))
        open(os.path.join(self.adir, "src", "pages", "api", "env.ts"), "w").write(ASTRO_EP)
        open(os.path.join(self.adir, "src", "pages", "api", "live.ts"), "w").write(
            'export const prerender = false; export const GET = () => new Response("alive");')
        env = {k: v for k, v in ENV.items() if k not in ("API_URL", "PORT", "SECRET_KEY", "MODE", "OTHER_VAR")}
        r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=self.adir, env=env, capture_output=True, text=True, timeout=600)
        return r.returncode == 0, r.stdout + r.stderr


def error_lines(log):
    """The `- ...` lines of the EnvInvalidVariables message (ANSI codes removed)."""
    log = re.sub(r"\x1b\[[0-9;]*m", "", log)
    at = log.find("The following environment variables defined in `env.schema` are invalid")
    if at < 0:
        return None
    out = []
    for line in log[at:].split("\n")[1:]:
        t = line.strip()
        if t.startswith("- "):
            out.append(t)
        elif out and not t:
            break
    return out


def spawn(cmd, cwd, port, env_extra):
    env = {k: v for k, v in ENV.items() if k not in ("API_URL", "PORT", "SECRET_KEY", "MODE", "OTHER_VAR", "HOST")}
    env.update(env_extra)
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=open(os.path.join(cwd, "run.log"), "w"), stderr=subprocess.STDOUT,
                         start_new_session=True)
    for _ in range(200):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return p
        except OSError:
            time.sleep(0.1)
    return p


def kill(p):
    try:
        os.killpg(p.pid, signal.SIGTERM)
        p.wait(5)
    except Exception:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except Exception:
            pass


class EnvSuite:
    def __init__(self):
        self.site = Site("rt-env-dummy", {}, output="server")

    def run(self):
        area = "rt_env"
        # 1, 2: build-time validation
        for name, env_text, vs, title in [
            ("rt-env-bad", BAD_ENV, False, "build fails with Astro's message for each invalid public variable (secrets skipped without validateSecrets)"),
            ("rt-env-bad-vs", BAD_ENV, True, "validateSecrets: the missing secret is reported too"),
        ]:
            pj = Proj(name, env_text, vs)
            a_ok, alog = pj.build_astro()
            b_ok = pj.site.build()
            theirs, ours = error_lines(alog), error_lines(pj.site.build_log)
            ok = (not a_ok) and (not b_ok) and theirs is not None and ours == theirs
            record(area, title, DOC + " (Astro build of the same schema and .env)", "\n".join(theirs or ["astro built?"]), ok,
                   "built=%s lines=%r | log %s" % (b_ok, ours, tail(pj.site.build_log, 300)), pj.site.dir, "extras/src/env.blood, rt/src/server.blood load_env")
            shutil.rmtree(pj.adir, ignore_errors=True)

        # 3: values, then public frozen / secrets from the runtime process environment
        pj = Proj("rt-env-good", GOOD_ENV)
        a_ok, alog = pj.build_astro()
        b_ok = pj.site.build()
        s = pj.site
        port = s.port
        cases = [
            ("values read by a page after a build from .env (runtime env has the secret)",
             {"SECRET_KEY": "runtime-secret-1", "OTHER_VAR": "raw value"}),
            ("public values stay as built when the server's environment changes; secrets follow the environment",
             {"SECRET_KEY": "runtime-secret-2", "API_URL": "https://changed.test", "MODE": "dev", "OTHER_VAR": ""}),
            ("a missing required runtime secret fails only the route using it", {}),
            ("an invalid required runtime secret fails only the route using it", {"SECRET_KEY": "short"}),
        ]
        for title, env_extra in cases:
            if not (a_ok and b_ok):
                record(area, title, DOC, "both build", False, "astro %s | blood %s" % (tail(alog, 200), tail(s.build_log, 300)))
                continue
            ap = spawn(["node", "dist/server/entry.mjs"], pj.adir, ASTRO_PORT, dict(env_extra, HOST="127.0.0.1", PORT=str(ASTRO_PORT)))
            try:
                class A:
                    url = "http://127.0.0.1:%d" % ASTRO_PORT
                    req = Site.req
                theirs = A().req("/api/env")
                alive = A().req("/api/live")
            finally:
                kill(ap)
            bp = spawn([BIN, "preview", "--port", str(port)], s.dir, port, env_extra)
            try:
                ours = s.req("/api/env")
                blive = s.req("/api/live")
            finally:
                kill(bp)
            if len(env_extra.get("SECRET_KEY", "")) < 8:
                expected = (theirs.status, alive.status, alive.text.strip())
                actual = (ours.status, blive.status, blive.text.strip())
                ok = expected == actual == (500, 200, "alive") and "short" not in ours.text and "from-file-secret" not in ours.text
                record(area, title, DOC + " (live Astro node server)", str(expected), ok, str(actual),
                       s.dir, "rt/src/ctx.blood check_secret, rt/src/gate.blood State.seal")
                continue
            ok = theirs.status == 200 and ours.status == 200 and ours.text.strip() == theirs.text.strip()
            record(area, title, DOC + " (live Astro node server)", theirs.text.strip().replace("\n", " | "), ok,
                   "%d %s" % (ours.status, ours.text.strip().replace("\n", " | ")), s.dir, "rt/src/server.blood load_env")
        shutil.rmtree(pj.adir, ignore_errors=True)
        if not os.environ.get("KEEP_FIXTURES"):
            shutil.rmtree(s.dir, ignore_errors=True)


def suites():
    return [EnvSuite()]
