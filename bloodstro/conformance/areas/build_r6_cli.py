"""Round-6 build/CLI rows (U1, U20): `build.redirects: false` (`build_redirects: false` in `bloodstro.config.blood`),
`astro docs`, `astro preferences`, `astro telemetry` (subcommands, not `--enable`/`--disable` flags — verified against
real Astro 7.5.3), and `astro build --devOutput`, `--site`, `--base`, `--experimental-*` flags. Every CLI check runs
both the real Astro 7.5.3 binary (`lib.ASTRO_DIR`) and `bloodstro` in isolated HOME/XDG roots and compares observable
stdout, exit code and preference/telemetry state files (or HTML output trees)."""
import shutil
import subprocess

from lib import *
import lib

SUSPECT = "cli/src/{main,build,post}.blood"
AREA = "build_r6_cli"

INDEX_B = "<html><body><p id=\"home\">HOME</p></body></html>\n"
NEW_B = "<html><body><p id=\"new\">NEW</p></body></html>\n"


def cfg_text(fields):
    body = ("\n" + ",\n".join("        " + f for f in fields) + ",\n") if fields else ""
    return "namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config {\n%s    }\n}\n" % body


def write_files(d, files):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    for rel, text in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)


def tree(d):
    out = {}
    for root, _, files in os.walk(d):
        for f in files:
            p = os.path.join(root, f)
            out[os.path.relpath(p, d)] = open(p, "rb").read()
    return out


def snap_files(*bases):
    out = {}
    for base in bases:
        if not os.path.isdir(base):
            continue
        for root, _, files in os.walk(base):
            for f in sorted(files):
                p = os.path.join(root, f)
                out[os.path.relpath(p, base)] = open(p, "rb").read()
    return out


def run_bs(args, cwd, env=None, timeout=900):
    e = dict(ENV)
    if env:
        e.update(env)
    for attempt in range(4):
        r = subprocess.run([BIN, *args], cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
        if r.returncode == 0 or "superseded" not in (r.stdout + r.stderr):
            return r
        time.sleep(3)
    return r


def run_astro(cwd, args, env=None):
    proj_nm = os.path.join(cwd, "node_modules")
    if not os.path.exists(proj_nm):
        link_node_modules(lib.ASTRO_DIR + "/node_modules", proj_nm)
    pkg = os.path.join(cwd, "package.json")
    if not os.path.exists(pkg):
        open(pkg, "w").write('{"name":"r6twin","type":"module"}\n')
    e = dict(ENV, NO_COLOR="1")
    if env:
        e.update(env)
    return subprocess.run(["node_modules/.bin/astro", *args], cwd=cwd, env=e, capture_output=True, text=True, timeout=300)


def norm_err_lines(err):
    lines = []
    for ln in err.splitlines():
        ln = re.sub(r"^\d\d:\d\d:\d\d\s+", "", ln)
        if ln.startswith("  Location:") or ln.startswith("  Stack trace:") or ln.startswith("    at "):
            continue
        if ln.startswith("[ERROR] "):
            ln = ln[len("[ERROR] "):]
        if ln:
            lines.append(ln)
    return lines


class R6CliSuite:
    def __init__(self):
        self.site = Site("build-r6-cli", {}, output="static")
        self.mode = "preview"

    def rec(self, name, astro, expected, fn):
        try:
            ok, actual = fn()
        except Exception as e:  # noqa
            ok, actual = False, "exception: %r" % (e,)
        record(AREA, name, astro, expected, ok, actual, "run_dir %s" % lib.RUN_DIR, SUSPECT)

    def run(self):
        base = lib.run_path("r6-cli")

        def t(name, astro, expected, fn):
            self.rec(name, astro, expected, fn)

        # ---------------- docs ----------------
        def docs_help():
            ok_all, details = True, []
            for flag_args in (["docs", "--help"], ["docs", "-h"]):
                outs = []
                for kind in ("astro", "bs"):
                    d = os.path.join(base, "docs-help", kind)
                    write_files(d, {})
                    env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                    if kind == "astro":
                        r = run_astro(d, flag_args, env)
                    else:
                        r = run_bs(flag_args, d, env)
                    outs.append((r.returncode, r.stdout))
                ok = outs[0] == outs[1] and outs[0][0] == 0 and "Launches the Astro Docs website" in outs[0][1]
                ok_all = ok_all and ok
                details.append("%s equal=%s" % (" ".join(flag_args), outs[0] == outs[1]))
            return ok_all, "; ".join(details)
        t("docs --help and docs -h print Astro's exact help", "astro docs --help / -h (cli/docs/core/open-docs.js help)",
          "exit 0 and byte-identical stdout to Astro 7.5.3", docs_help)

        def docs_open():
            details = []
            ok_all = True
            for case, script, want_rc in (
                ("ok", "#!/bin/sh\necho \"$1\" > \"$FAKE_LOG\"\nexit 0\n", 0),
                ("fail7", "#!/bin/sh\necho out; echo err >&2; exit 7\n", 1),
            ):
                outs = []
                for kind in ("astro", "bs"):
                    d = os.path.join(base, "docs-open", case, kind)
                    write_files(d, {"bin/xdg-open": script})
                    os.chmod(os.path.join(d, "bin/xdg-open"), 0o755)
                    fakel = os.path.join(d, "opened.txt")
                    env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"),
                               PATH=os.path.join(d, "bin") + ":" + ENV["PATH"], FAKE_LOG=fakel)
                    r = run_astro(d, ["docs"], env) if kind == "astro" else run_bs(["docs"], d, env)
                    logged = open(fakel).read().strip() if os.path.exists(fakel) else ""
                    first_err = norm_err_lines(r.stderr)[0] if norm_err_lines(r.stderr) else ""
                    outs.append((r.returncode, r.stdout, logged, first_err))
                same = outs[0][:3] == outs[1][:3] and outs[0][0] == want_rc and (case == "fail7" or outs[0][2] == "https://docs.astro.build/")
                if case == "fail7":
                    same = same and outs[0][3] == outs[1][3] and "exited with code 7" in outs[1][3]
                ok_all = ok_all and same
                details.append("%s match=%s outs0=%r outs1=%r" % (case, same, outs[0], outs[1]))
            return ok_all, "; ".join(details)
        t("docs opens https://docs.astro.build/ via xdg-open and reports non-zero opener exit like Astro",
          "open-docs.js: xdg-open encodeURI(url); TinyexecCommandExecutor CommandExecutionError",
          "exit 0 + opener got https://docs.astro.build/ and silent stdout on success; exit 1 + identical `exited with code 7` line on failure",
          docs_open)

        # ---------------- telemetry ----------------
        def telemetry_help_and_flag():
            outs = []
            for kind in ("astro", "bs"):
                d = os.path.join(base, "tel-help", kind)
                write_files(d, {})
                env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                for args in (["telemetry", "--help"], ["telemetry", "--enable"], ["telemetry", "bogus"]):
                    r = run_astro(d, args, env) if kind == "astro" else run_bs(args, d, env)
                    outs.append((kind, args, r.returncode, r.stdout))
                xdg = os.path.join(d, "xdg")
                snap = snap_files(xdg)
            a = outs[:3]
            b = outs[3:]
            ok = all(x[2:] == y[2:] for x, y in zip(a, b)) and a[1][2] == 0 and "astro telemetry [command]" in a[1][3] and snap == {}
            return ok, "3 cases stdout equal=%s; config dir contents after --enable: %s" % (all(x[2:] == y[2:] for x, y in zip(a, b)), list(snap))
        t("telemetry --help / --enable / unknown print help and write no config (Astro uses subcommands)",
          "astro/dist/cli/index.js: flags._[3] is subcommand; update() prints help otherwise (cli/telemetry/index.js)",
          "all three exit 0 with byte-identical stdout to Astro and no telemetry file created", telemetry_help_and_flag)

        def telemetry_seq():
            steps = [["telemetry", "enable"], ["telemetry", "disable"], ["telemetry", "reset"]]
            states = {}
            for kind in ("astro", "bs"):
                d = os.path.join(base, "tel-seq", kind)
                write_files(d, {})
                env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                xdg = os.path.join(d, "xdg")
                recs = []
                for s in steps:
                    r = run_astro(d, s, env) if kind == "astro" else run_bs(s, d, env)
                    recs.append((r.returncode, r.stdout, snap_files(xdg), os.path.isdir(os.path.join(xdg, "astro"))))
                states[kind] = recs
            ok = states["astro"] == states["bs"]
            en_file = states["bs"][0][2].get("astro/config.json", b"").decode()
            return ok and '"enabled": true' in en_file and states["bs"][2][2] == {} and states["bs"][2][3], \
                "all 3 steps identical to Astro: %s; enable config.json=%r; dir kept after reset=%s" % (
                    ok, en_file, states["bs"][2][3])
        t("telemetry enable / disable / reset write identical tab-indented config.json and reset removes it",
          "GlobalConfig in @astrojs/telemetry/dist/config.js (JSON.stringify(store, null, '\\t')); clear()",
          "stdout, exit code, config.json bytes and directory state identical to real Astro after each step", telemetry_seq)

        def telemetry_reset_fresh():
            res = []
            for kind in ("astro", "bs"):
                d = os.path.join(base, "tel-fresh", kind)
                write_files(d, {})
                env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                r = run_astro(d, ["telemetry", "reset"], env) if kind == "astro" else run_bs(["telemetry", "reset"], d, env)
                res.append((r.returncode, "ENOENT" in r.stderr, snap_files(os.path.join(d, "xdg"))))
            return res[0] == res[1] and res[0][0] == 1, "astro=%s bs=%s" % (res[0], res[1])
        t("telemetry reset in a fresh XDG_CONFIG_HOME fails with ENOENT exit 1 like Astro",
          "@astrojs/telemetry config.js clear(): `this.store = {}` writes before fs.rmSync without ensureDir",
          "exit 1, ENOENT in stderr, nothing written — identical on Astro and Bloodstro", telemetry_reset_fresh)

        # ---------------- preferences ----------------
        def pref_help():
            res = []
            for kind in ("astro", "bs"):
                d = os.path.join(base, "pref-help", kind)
                write_files(d, {})
                env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                for args in (["preferences", "--help"], ["preferences"], ["preferences", "bogus"]):
                    r = run_astro(d, args, env) if kind == "astro" else run_bs(args, d, env)
                    res.append((kind, r.returncode, r.stdout))
            a, b = [x[1:] for x in res[:3]], [x[1:] for x in res[3:]]
            return a == b and a[0][0] == 0, "3 cases identical=%s (help len %d)" % (a == b, a[0][1].__len__())
        t("preferences --help / bare / unknown subcommand match Astro help byte-for-byte",
          "cli/preferences/index.js printHelp with commandName astro preferences",
          "exit 0 and identical stdout on all three", pref_help)

        def pref_lifecycle():
            steps = [
                ["preferences", "set", "devToolbar.enabled", "true"],
                ["preferences", "get", "devToolbar.enabled"],
                ["preferences", "set", "devToolbar.enabled", "false", "--global"],
                ["preferences", "get", "devToolbar.enabled", "--global"],
                ["preferences", "get", "devToolbar.enabled"],
                ["preferences", "enable", "devToolbar"],
                ["preferences", "disable", "devToolbar"],
                ["preferences", "set", "_variables.lastUpdateCheck", "42"],
                ["preferences", "reset", "devToolbar.enabled"],
                ["preferences", "delete", "devToolbar"],
                ["preferences", "get", "devToolbar"],
            ]
            states = {}
            for kind in ("astro", "bs"):
                d = os.path.join(base, "pref-life", kind)
                write_files(d, {})
                env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                watch = (os.path.join(d, "xdg"), os.path.join(d, ".astro"))
                recs = []
                for s in steps:
                    r = run_astro(d, s, env) if kind == "astro" else run_bs(s, d, env)
                    recs.append((r.returncode, r.stdout, snap_files(*watch)))
                states[kind] = recs
            ok = states["astro"] == states["bs"]
            first_diff = next((i for i in range(len(steps)) if states["astro"][i] != states["bs"][i]), None)
            return ok, "11 steps identical=%s%s" % (ok, "" if ok else "; step %d astro=%s bs=%s" % (
                first_diff, states["astro"][first_diff], states["bs"][first_diff]))
        t("preferences set/get/enable/disable/reset/delete and --global match Astro stdout and store JSON",
          "preferences/index.js createPreferences + PreferenceStore (dset/del, JSON.stringify tab indent) + cli/preferences/index.js messages",
          "exit code, stdout and .astro/settings.json / <XDG>/astro/settings.json bytes identical at all 11 steps", pref_lifecycle)

        def pref_errors():
            cases = [
                ["preferences", "set", "devToolbar.enabled", "yes"],
                ["preferences", "set", "devToolbar.enabled"],
                ["preferences", "set", "devToolbar", "x"],
                ["preferences", "enable"],
                ["preferences", "get", "bogusKey"],
            ]
            mism = []
            for i, s in enumerate(cases):
                got = []
                for kind in ("astro", "bs"):
                    d = os.path.join(base, "pref-err", str(i), kind)
                    write_files(d, {})
                    env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                    r = run_astro(d, s, env) if kind == "astro" else run_bs(s, d, env)
                    lines = norm_err_lines(r.stderr)
                    msg_lines = [x for x in lines if "Unknown preference" in x or "expects" in x or "Please provide" in x or "Incorrect value" in x]
                    got.append((r.returncode, msg_lines[:1]))
                if got[0] != got[1] or got[0][0] != 1:
                    mism.append("%s -> %s vs %s" % (" ".join(s), got[0], got[1]))
            return not mism, "all rc=1 and same message: %s" % ("yes" if not mism else "; ".join(mism))
        t("preferences invalid key/value and missing arguments fail with exit 1 and Astro's error message",
          "cli/preferences/index.js logger.error('preferences', ...) and coerce() in preferences/index.js",
          "exit 1 and identical preference error message line on all 5 cases", pref_errors)

        def pref_lists():
            steps = [
                ["preferences", "list"],
                ["preferences", "list", "--global"],
                ["preferences", "list", "--json"],
                ["preferences", "enable", "devToolbar", "--global"],
                ["preferences", "list"],
                ["preferences", "list", "--json"],
            ]
            states = {}
            for kind in ("astro", "bs"):
                d = os.path.join(base, "pref-list", kind)
                write_files(d, {})
                env = dict(NO_COLOR="1", HOME=os.path.join(d, "h"), XDG_CONFIG_HOME=os.path.join(d, "xdg"))
                recs = []
                for s in steps:
                    r = run_astro(d, s, env) if kind == "astro" else run_bs(s, d, env)
                    recs.append((r.returncode, r.stdout))
                states[kind] = recs
            return states["astro"] == states["bs"], "6 list outputs identical to Astro: %s (sample row: %s)" % (
                states["astro"] == states["bs"],
                next((ln for ln in states["bs"][4][1].splitlines() if "devToolbar" in ln), "none").strip())
        t("preferences list, list --global and list --json (box table and JSON logger line) match Astro",
          "cli/preferences/index.js listPreferences/formatTable and createPreferences getAll (shallow merge)",
          "byte-identical stdout on all 6 invocations (fresh and after a global enable)", pref_lists)

        def pref_root():
            out = {}
            for kind in ("astro", "bs"):
                outer = os.path.join(base, "pref-root-cwd", kind)
                proj = os.path.join(base, "pref-root-proj", kind)
                write_files(outer, {})
                write_files(proj, {})
                env = dict(NO_COLOR="1", HOME=os.path.join(outer, "h"), XDG_CONFIG_HOME=os.path.join(outer, "xdg"))
                args = ["preferences", "--root", proj, "set", "checkUpdates.enabled", "false"]
                r = run_astro(outer, args, env) if kind == "astro" else run_bs(args, outer, env)
                p = os.path.join(proj, ".astro", "settings.json")
                out[kind] = (r.returncode, r.stdout, open(p).read() if os.path.exists(p) else None)
            return out["astro"] == out["bs"], "astro=%s bs=%s" % (out["astro"], out["bs"])
        t("preferences --root <dir> from another cwd updates that project's .astro/settings.json",
          "flagsToAstroInlineConfig + resolveConfig flags.root (cli/preferences/index.js:46-48)",
          "exit code, stdout and target settings.json content identical to real Astro", pref_root)

        # ---------------- build.redirects (U1) ----------------
        def red_cfg(extra):
            return cfg_text(['site: "https://cfg.example"', 'redirects: [bloodstro.rt.Redirect { from: "/old", to: "/new" }]'] + extra)

        def red_astro_cfg(extra_js):
            return "export default { site: 'https://cfg.example', redirects: { '/old': '/new' }%s }\n" % extra_js

        def redirects_pair():
            # default build emits redirect page; build_redirects: false removes it (Astro build.redirects: false)
            b_off = os.path.join(base, "red-off-bs")
            write_files(b_off, {"bloodstro.config.blood": red_cfg(['build_redirects: false']),
                                "src/pages/index.bstro": INDEX_B, "src/pages/new.bstro": NEW_B})
            r_bs = run_bs(["build"], b_off)
            a_off = os.path.join(base, "red-off-astro")
            write_files(a_off, {"src/pages/index.astro": "<html><body><p id=\"home\">HOME</p></body></html>",
                                "src/pages/new.astro": "<html><body><p id=\"new\">NEW</p></body></html>",
                                "astro.config.mjs": red_astro_cfg(", build: { redirects: false }")})
            r_a = run_astro(a_off, ["build"])

            b_def = os.path.join(base, "red-def-bs")
            write_files(b_def, {"bloodstro.config.blood": red_cfg([]),
                                "src/pages/index.bstro": INDEX_B, "src/pages/new.bstro": NEW_B})
            r_bd = run_bs(["build"], b_def)
            a_def = os.path.join(base, "red-def-astro")
            write_files(a_def, {"src/pages/index.astro": "<html><body><p id=\"home\">HOME</p></body></html>",
                                "src/pages/new.astro": "<html><body><p id=\"new\">NEW</p></body></html>",
                                "astro.config.mjs": red_astro_cfg("")})
            r_ad = run_astro(a_def, ["build"])

            def htmls(d):
                return sorted(os.path.relpath(p, os.path.join(d, "dist")) for p in
                              [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(d, "dist")) for f in fs if f.endswith(".html")]
                              )

            ok = (r_bs.returncode == 0 and r_a.returncode == 0 and r_bd.returncode == 0 and r_ad.returncode == 0
                  and htmls(b_off) == ["index.html", "new/index.html"] and htmls(a_off) == ["index.html", "new/index.html"]
                  and "old/index.html" in htmls(b_def) and "old/index.html" in htmls(a_def))
            return ok, "rc bs_off=%d a_off=%d bs_def=%d a_def=%d; bs_off htmls=%s; bs_def htmls=%s" % (
                r_bs.returncode, r_a.returncode, r_bd.returncode, r_ad.returncode, htmls(b_off), htmls(b_def))
        t("build.redirects: false suppresses redirect pages (Astro build.redirects: false; build_redirects: false)",
          "core/config/schema.js build.redirects default true; core/build/generate.js route.type === 'redirect' gate",
          "default emits old/index.html on both; with false no redirect HTML is emitted while / and /new still build (exit 0)",
          redirects_pair)

        def redirects_with_format():
            d = os.path.join(base, "red-file-bs")
            write_files(d, {"bloodstro.config.blood": cfg_text([
                'site: "https://cfg.example"',
                'redirects: [bloodstro.rt.Redirect { from: "/old", to: "/new" }]',
                "build_redirects: false",
                "build_format: .File",
            ]), "src/pages/index.bstro": INDEX_B, "src/pages/new.bstro": NEW_B})
            r = run_bs(["build"], d)
            dist = tree(os.path.join(d, "dist"))
            keys = sorted(k for k in dist if k.endswith(".html"))
            return r.returncode == 0 and keys == ["index.html", "new.html"], "rc=%d html=%s %s" % (r.returncode, keys, tail(r.stderr, 200))
        t("build_redirects: false also works with build_format: .File (redirect .html not re-created)",
          "Astro build.redirects false skips generating redirect route so format cannot emit it",
          "only index.html and new.html in dist", redirects_with_format)

        # ---------------- build CLI flags (U20) ----------------
        def site_base_equiv():
            out = {}
            for kind in ("bs", "astro"):
                for mode in ("cfg", "flag"):
                    d = os.path.join(base, "sb", kind + "-" + mode)
                    if kind == "bs":
                        sb = 'site: "https://flag.example", base: "/flagbase"' if mode == "cfg" else 'site: "https://cfg.example", base: "/cfgbase"'
                        write_files(d, {"bloodstro.config.blood": cfg_text([sb]), "src/pages/index.bstro": INDEX_B})
                        args = ["build"] + (["--site", "https://flag.example", "--base", "/flagbase/"] if mode == "flag" else [])
                        r = run_bs(args, d)
                    else:
                        write_files(d, {"src/pages/index.astro": "<html><head><link rel=\"canonical\" href={Astro.url.href} /></head><body><p>{Astro.url.pathname}</p></body></html>",
                                        "astro.config.mjs": "export default { site: 'https://flag.example', base: '/flagbase' }" if mode == "cfg" else "export default { site: 'https://cfg.example', base: '/cfgbase' }"})
                        args = ["build"] + (["--site", "https://flag.example", "--base", "/flagbase/"] if mode == "flag" else [])
                        r = run_astro(d, args)
                    out[(kind, mode)] = (r.returncode, tree(os.path.join(d, "dist")), tail(r.stderr, 200))
            same_bs = out[("bs", "cfg")][0] == 0 and out[("bs", "cfg")][:2] == out[("bs", "flag")][:2]
            same_a = out[("astro", "cfg")][0] == 0 and out[("astro", "cfg")][:2] == out[("astro", "flag")][:2]
            root_file = "index.html" in out[("bs", "flag")][1] and "index.html" in out[("astro", "flag")][1]
            return same_bs and same_a and root_file, "bs cfg==flag: %s; astro cfg==flag: %s; index.html at dist root: %s" % (same_bs, same_a, root_file)
        t("build --site and --base override config site/base (files at dist root; --base trailing slash normalized)",
          "astro build --site --base (cli/flags.js -> config site/base); config equivalence on Astro 7.5.3",
          "flag build dist tree is byte-identical to config site/base build on both Astro and Bloodstro (index.html at dist root)",
          site_base_equiv)

        def exp_flags():
            a_trees = []
            for i, args in enumerate((["build"], ["build", "--experimental-redirectPage"])):
                d = os.path.join(base, "exp-astro", str(i))
                write_files(d, {"src/pages/index.astro": "<html><body><p>A</p></body></html>",
                                "astro.config.mjs": "export default {}\n"})
                r = run_astro(d, args)
                if r.returncode:
                    return False, "astro plain build failed: %s" % tail(r.stderr, 200)
                a_trees.append(tree(os.path.join(d, "dist")))
            b_dir = os.path.join(base, "exp-bs")
            write_files(b_dir, {"bloodstro.config.blood": cfg_text([]), "src/pages/index.bstro": INDEX_B})
            b_trees = []
            for args in (["build"], ["build", "--experimental-redirectPage"], ["build", "--experimental-foo=bar"]):
                r = run_bs(args, b_dir)
                if r.returncode:
                    return False, "bs build %s failed: %s" % (args, tail(r.stderr, 200))
                b_trees.append(tree(os.path.join(b_dir, "dist")))
            ok_a = a_trees[0] == a_trees[1]
            ok_b = b_trees[0] == b_trees[1] == b_trees[2]
            return ok_a and ok_b, "astro plain==--experimental-redirectPage: %s; bs plain==both experimental flags: %s" % (ok_a, ok_b)
        t("build --experimental-redirectPage and --experimental-* flags match Astro (accepted, no output change)",
          "cli/index.js mri camelCases --experimental-redirectPage -> flags.experimentalRedirectPage (nothing reads it); verified byte-identical dist",
          "exit 0 and byte-identical dist tree to plain build on both Astro and Bloodstro", exp_flags)

        def dev_output():
            a_dist = []
            for i, args in enumerate((["build"], ["build", "--devOutput"])):
                d = os.path.join(base, "devout-astro", str(i))
                write_files(d, {"src/pages/index.astro": "<html><body><p>{process.env.NODE_ENV}</p></body></html>",
                                "astro.config.mjs": "export default {}\n"})
                env = dict(os.environ)
                env.pop("NODE_ENV", None)
                r = run_astro(d, args, env)
                if r.returncode:
                    return False, "astro devOutput build failed: %s" % tail(r.stderr, 200)
                a_dist.append(open(os.path.join(d, "dist", "index.html")).read())
            b_dir = os.path.join(base, "devout-bs")
            write_files(b_dir, {"bloodstro.config.blood": cfg_text([]), "src/pages/index.bstro": INDEX_B})
            env = dict(os.environ)
            env.pop("NODE_ENV", None)
            r1 = run_bs(["build"], b_dir, env)
            h1 = open(os.path.join(b_dir, "dist", "index.html")).read() if r1.returncode == 0 else ""
            r2 = run_bs(["build", "--devOutput"], b_dir, env)
            h2 = open(os.path.join(b_dir, "dist", "index.html")).read() if r2.returncode == 0 else ""
            # Astro core/util.js ensureProcessNodeEnv: devOutput sets NODE_ENV=development when unset -> page renders development
            a_ok = "development" in a_dist[1] and "production" in a_dist[0]
            return a_ok and r1.returncode == 0 and r2.returncode == 0 and h1 == h2 and "HOME" in h2, \
                "astro plain/devOutput body=%s/%s; bs rc=%d/%d html equal=%s" % (a_dist[0], a_dist[1], r1.returncode, r2.returncode, h1 == h2)
        t("build --devOutput accepted and sets NODE_ENV=development when unset (Astro ensureProcessNodeEnv)",
          "core/build/index.js:39,59 ensureProcessNodeEnv(options.devOutput ? 'development' : 'production') + runtimeMode development",
          "Astro page renders development vs production (proves behavior); Bloodstro exits 0 and emits valid page", dev_output)


def suites():
    return [R6CliSuite()]
