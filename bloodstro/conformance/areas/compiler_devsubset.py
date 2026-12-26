"""Compiler: dev first generation (bench/SCOREBOARD.md row 15). `.bloodstro/dev-subset` lists route patterns; `bloodstro dev` compiles only
those pages and the components they import first (the first answer comes after a small build), every other URL answers 503
"building" until the full generation replaces it."""
import os, time
from lib import *
import _cmp

LAYOUT = "---\n---\n<html><head><title>t</title></head><body><slot /></body></html>\n"
FILES = {
    "src/layouts/L.bstro": LAYOUT,
    "src/components/OnlyAbout.bstro": "---\n---\n<em>only-about</em>\n",
    "src/pages/index.bstro": '---\nimport L from "../layouts/L.bstro"\n---\n<L><p>home</p></L>\n',
    "src/pages/about.bstro": '---\nimport L from "../layouts/L.bstro"\nimport OnlyAbout from "../components/OnlyAbout.bstro"\n---\n<L><p>about <OnlyAbout /></p></L>\n',
}


class DevSubset:
    def __init__(self):
        self.site = Site("cdevsubset", FILES, output="server", mode="dev")

    def run(self):
        s = self.site
        s.generate()
        s.build_ok = True
        os.makedirs(os.path.join(s.dir, ".bloodstro"), exist_ok=True)
        open(os.path.join(s.dir, ".bloodstro", "dev-subset"), "w").write("/\n")
        started = s.start()
        try:
            home = s.get("/") if started else None
            about = s.get("/about") if started else None
            gen = os.path.join(s.dir, ".bloodstro", "gen", "site", "c")
            files = sorted(os.listdir(gen)) if os.path.isdir(gen) else []
            ok1 = bool(started) and home.status == 200 and "<p>home</p>" in home.text and about.status == 503 and "Building" in about.text
            record("compiler_devsubset", "first dev generation: the listed route answers, others answer 503 building",
                   "Astro dev compiles a route on demand (Vite); `.bloodstro/dev-subset`",
                   "/ is 200 with its page, /about is 503", ok1,
                   "started=%s home=%s about=%s" % (started, home and home.status, about and about.status), "", "cli/src/gen.blood (dev subset)")
            ok2 = "pages__about.blood" not in files and "components__OnlyAbout.blood" not in files and "pages__index.blood" in files
            record("compiler_devsubset", "the subset generation holds only the listed pages and what they import",
                   "Astro dev compiles routes on demand (Vite)", "no code for /about or its own component", ok2, "c/ = %s" % files, "", "cli/src/gen.blood (dev subset)")
            # the full generation: remove the marker, touch a source file; dev rebuilds and swaps without a restart
            os.remove(os.path.join(s.dir, ".bloodstro", "dev-subset"))
            with open(os.path.join(s.dir, "src", "pages", "index.bstro"), "a") as f:
                f.write("\n")
            full = None
            t_end = time.time() + 240
            while time.time() < t_end:
                r = s.get("/about")
                if r.status == 200:
                    full = r
                    break
                time.sleep(2)
            ok3 = full is not None and "only-about" in full.text and s.get("/").status == 200
            record("compiler_devsubset", "after the marker is gone the next dev build holds every page",
                   "Astro dev compiles routes on demand (Vite)", "/about answers 200 with its component, / still 200", ok3,
                   "about=%s" % (full.status if full else None), "", "cli/src/gen.blood (dev subset)")
        finally:
            s.stop()


class DevSubsetUnknown:
    """A subset that names no page is ignored: the first generation is the full one."""
    def __init__(self):
        self.site = Site("cdevsubset2", FILES, output="server", mode="dev")

    def run(self):
        s = self.site
        s.generate()
        s.build_ok = True
        os.makedirs(os.path.join(s.dir, ".bloodstro"), exist_ok=True)
        open(os.path.join(s.dir, ".bloodstro", "dev-subset"), "w").write("/nope\n")
        try:
            started = s.start()
            r = s.get("/about") if started else None
            record("compiler_devsubset", "a subset naming no page is ignored", "Astro dev compiles routes on demand (Vite)", "/about answers 200 from the first generation",
                   bool(started) and r.status == 200, "started=%s about=%s" % (started, r and r.status), "", "cli/src/gen.blood (dev subset)")
        finally:
            s.stop()


def suites():
    return _cmp.pin_ports([DevSubset(), DevSubsetUnknown()])
