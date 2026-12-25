"""Compiler: `transition:name`, `transition:animate`, `transition:persist`. The same template is built with Astro 7.5.3; the
transition names, animation names, durations and persist ids that Astro writes must be the ones Bloodstro writes
(attribute and scope names differ: `data-astro-transition-scope` / `data-astro-transition-persist` vs `data-bs-ts` / `data-bs-persist`)."""
import json, os, re, subprocess
from lib import *
import _cmp

DOC = "docs.astro.build/en/guides/view-transitions/#naming-a-transition"


def with_css(site, html):
    """Our page with its linked stylesheets inlined (static transition CSS is hoisted into the page stylesheet)."""
    extra = ""
    for href in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html):
        extra += "<style>%s</style>" % site.get(href).text
    return html + extra


def facts(html, astro, full=False):
    """Names and animations of every element, in document order, independent of hashes and whitespace."""
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    css = re.sub(r"\s+", "", css)
    names = re.findall(r"view-transition-name:([^;}]+)", css)
    # a rule per element: ::view-transition-old(NAME){...animation-name:A,B...}
    anims = []
    for m in re.finditer(r"([^{}]*)::view-transition-(old|new|group)\(([^)]+)\)\{([^}]*)\}", css):
        pre, image, nm, body = m.groups()
        back = "back" in pre
        an = re.search(r"animation-name:([^;]+)", body)
        dur = re.search(r"animation-duration:([^;]+)", body)
        # full: every animation-* declaration, so easing, delay, fill mode, direction and name lists are compared too
        decl = ";".join(sorted("%s:%s" % (k, v) for k, v in re.findall(r"(animation-[a-z-]+):([^;]+)", body))) if full else ""
        anims.append((nm if not nm.startswith("astro-") and not nm.startswith("bs-t") else "<auto>", image, back,
                      an.group(1).replace("astro", "").replace("bs", "") if an else ("none" if "animation:none" in body else ""),
                      dur.group(1) if dur else "", decl))
    # a backwards rule equal to the forwards one (Astro writes both for fade) says nothing new
    fwd = {(a[0], a[1], a[3], a[4], a[5]) for a in anims if not a[2]}
    anims = [a for a in anims if not (a[2] and (a[0], a[1], a[3], a[4], a[5]) in fwd)]
    pers = re.findall(r'data-(?:astro-transition|bs)-persist="([^"]*)"', html)
    pers = ["<auto>" if p.startswith(("astro-", "bs-p")) else p for p in pers]
    pprops = re.findall(r"data-(?:astro-transition|bs)-persist-props(?:=\"([^\"]*)\")?", html)
    scopes = len(re.findall(r'data-(?:astro-transition-scope|bs-ts)="', re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.S)))
    return dict(names=["<auto>" if n.startswith(("astro-", "bs-t")) else n for n in names], anims=sorted(anims), persist=pers, persist_props=pprops, scopes=scopes)


ITEMS = [
    dict(id="t_name", astro='<div transition:name="hero">x</div>', blood='<div transition:name="hero">x</div>', cite=DOC),
    dict(id="t_name_special", astro='<div transition:name="a b.c_d">x</div>', blood='<div transition:name="a b.c_d">x</div>',
         cite="Astro re-encodes names to valid CSS identifiers (reEncode)"),
    dict(id="t_animate_slide", astro='<div transition:animate="slide">x</div>', blood='<div transition:animate="slide">x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#built-in-animation-directives"),
    dict(id="t_animate_fade_named", astro='<main transition:name="m" transition:animate="fade">x</main>', blood='<main transition:name="m" transition:animate="fade">x</main>'),
    dict(id="t_animate_none", astro='<div transition:animate="none">x</div>', blood='<div transition:animate="none">x</div>'),
    dict(id="t_animate_initial", astro='<div transition:animate="initial">x</div>', blood='<div transition:animate="initial">x</div>'),
    dict(id="t_fade_duration_str", front_astro='import { fade } from "astro:transitions"', front_blood="",
         astro='<div transition:animate={fade({ duration: "0.4s" })}>x</div>', blood='<div transition:animate={fade({ duration: "0.4s" })}>x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#customizing-animations: fade({ duration })"),
    dict(id="t_fade_duration_num", front_astro='import { fade } from "astro:transitions"', front_blood="",
         astro='<div transition:animate={fade({ duration: 250 })}>x</div>', blood='<div transition:animate={fade({ duration: 250 })}>x</div>'),
    dict(id="t_slide_duration", front_astro='import { slide } from "astro:transitions"', front_blood="",
         astro='<div transition:name="s" transition:animate={slide({ duration: "300ms" })}>x</div>',
         blood='<div transition:name="s" transition:animate={slide({ duration: "300ms" })}>x</div>'),
    dict(id="t_persist", astro='<div transition:persist>x</div>', blood='<div transition:persist>x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#maintaining-state"),
    dict(id="t_persist_named", astro='<audio transition:persist="player" controls></audio>', blood='<audio transition:persist="player" controls></audio>'),
    dict(id="t_dynamic_name", front_astro="const ids = ['a', 'b']", front_blood='let ids: Vec<str> = ["a", "b"]',
         astro="<ul>{ids.map(i => <li transition:name={`item-${i}`}>{i}</li>)}</ul>",
         blood='<ul>{ids.map { i => <li transition:name={"item-${i}"}>{i}</li> }}</ul>', cite="transition:name takes an expression"),
    dict(id="t_obj_pair", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: { name: 'a', duration: '0.5s', easing: 'ease-in' }, new: { name: 'b', duration: 250, delay: '10ms', fillMode: 'both', direction: 'reverse' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: { name: "a", duration: "0.5s", easing: "ease-in" }, new: { name: "b", duration: 250, delay: "10ms", fillMode: "both", direction: "reverse" } } }}>x</div>',
         cite="docs.astro.build/en/guides/view-transitions/#custom-animations: TransitionDirectionalAnimations"),
    dict(id="t_obj_back", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: { name: 'a' }, new: { name: 'b' } }, backwards: { old: { name: 'c', duration: '1s' }, new: { name: 'd', duration: '1s' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: { name: "a" }, new: { name: "b" } }, backwards: { old: { name: "c", duration: "1s" }, new: { name: "d", duration: "1s" } } }}>x</div>'),
    dict(id="t_obj_list", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: [{ name: 'a', duration: '1s' }, { name: 'b', duration: '2s', easing: 'linear' }], new: { name: 'c' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: [{ name: "a", duration: "1s" }, { name: "b", duration: "2s", easing: "linear" }], new: { name: "c" } } }}>x</div>',
         cite="an image takes one animation or a list; each property lists one value per animation"),
    dict(id="t_obj_group_custom", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { group: { name: 'g', duration: '0.3s' } }, swipe: { old: { name: 's' } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { group: { name: "g", duration: "0.3s" } }, swipe: { old: { name: "s" } } }}>x</div>',
         cite="any image (group) and any direction name is written"),
    dict(id="t_obj_zero", full=True, astro="<div transition:name=\"o\" transition:animate={{ forwards: { old: { name: 'a', duration: 0, delay: 0 } } }}>x</div>",
         blood='<div transition:name="o" transition:animate={{ forwards: { old: { name: "a", duration: 0, delay: 0 } } }}>x</div>',
         cite="stringifyAnimations skips falsy duration and delay"),
    dict(id="t_unknown_animate", astro='<div transition:name="o" transition:animate="bounce">x</div>', blood='<div transition:name="o" transition:animate="bounce">x</div>',
         cite="renderTransition: an unknown animation name adds only the view-transition-name rule"),
    dict(id="t_persist_props", astro="<div transition:persist-props>a</div>", blood="<div transition:persist-props>a</div>",
         cite="docs.astro.build/en/guides/view-transitions/#transitionpersist-props"),
    dict(id="t_persist_props_value", astro='<div transition:persist transition:persist-props="false">a</div><div transition:persist="k" transition:persist-props={true}>b</div>',
         blood='<div transition:persist transition:persist-props="false">a</div><div transition:persist="k" transition:persist-props={true}>b</div>'),
    dict(id="t_persist_uses_name", astro='<div transition:persist transition:name="player">a</div>', blood='<div transition:persist transition:name="player">a</div>',
         cite="the persist id is the transition name when there is one"),
]


def fn_for(it, tw):
    def fn(s):
        r = s.get("/" + it["id"])
        if r.status != 200:
            return False, "status %d: %s" % (r.status, r.text[:200])
        ours = facts(with_css(s, r.text), False, it.get("full", False))
        want = tw.pages.get(it["id"])
        if want is None:
            return False, "Astro twin did not build: " + tail(tw.log)
        theirs = facts(want, True, it.get("full", False))
        return ours == theirs, "ours=%r | astro=%r" % (ours, theirs)
    return fn


HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
NAV = {
    "src/pages/a.bstro": '---\n---\n<html><head><title>A</title></head><body><h1 id="h">Page A</h1><input id="q" transition:persist="q" transition:name="q"><div id="pp" props="1" transition:persist="pp"></div><div id="pk" props="1" transition:persist="pk" transition:persist-props></div><a id="go" href="/b">to b</a></body></html>\n',
    "src/pages/b.bstro": '---\n---\n<html><head><title>B</title></head><body><h1 id="h">Page B</h1><input id="q" transition:persist="q" transition:name="q"><div id="pp" props="2" transition:persist="pp"></div><div id="pk" props="2" transition:persist="pk" transition:persist-props></div><a href="/a">to a</a></body></html>\n',
}


def nav_suite():
    s = Site("ctrans-nav", NAV, output="server", config_extra="        view_transitions: true")
    su = Suite(s, "compiler_transition", "extras/assets/bs-router.js (data-bs-persist, data-bs-direction), cli/src/codegen.blood")
    cache = {}

    def probe(site):
        if "r" not in cache:
            r = subprocess.run([PY, os.path.join(HERE, "_transition_browser.py"), "http://127.0.0.1:%d" % s.port], capture_output=True, text=True, timeout=120)
            cache["r"] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-400:]}
        return cache["r"]
    su.t("transition:persist keeps the same element and its value across a router navigation", "docs.astro.build/en/guides/view-transitions/#maintaining-state",
         "same DOM node, value kept, no full reload",
         lambda site: (lambda v: (v.get("same_node") is True and v.get("value_kept") == "hello" and v.get("no_reload") is True and not v.get("errors"), v))(probe(site)), browser=True)
    su.t("a kept element takes the new page's props unless it has transition:persist-props", "astro 7.5.3 swap-functions.js swapBodyElement shouldCopyProps",
         "props 2 on the plain kept element, props 1 on the one with transition:persist-props",
         lambda site: (lambda v: (v.get("props_copied") == "2" and v.get("props_kept") == "1" and not v.get("errors"), v))(probe(site)), browser=True)
    su.t("the router tells animations the direction", "Astro sets data-astro-transition=forward|back on <html> during the transition",
         "forward on a click, back on history back, attribute removed afterwards",
         lambda site: (lambda v: ("forward" in v.get("dirs", []) and "back" in v.get("dirs", []) and v.get("after_clear") is False, v))(probe(site)), browser=True)
    return su


def suites():
    tw = Twin("ctrans")
    tw.build({}, {it["id"]: "---\n%s\n---\n<html><head><title>t</title></head><body>%s</body></html>\n" % (it.get("front_astro", ""), it["astro"]) for it in ITEMS})
    files = {"src/pages/%s.bstro" % it["id"]: "---\n%s\n---\n<html><head><title>t</title></head><body>%s</body></html>\n" % (it.get("front_blood", ""), it["blood"]) for it in ITEMS}
    s = Site("ctrans", files, output="server")
    su = Suite(s, "compiler_transition", "cli/src/codegen.blood gen_transition, cli/src/transition.blood")
    for it in ITEMS:
        su.t(it["id"], it.get("cite", DOC), "same transition names, animations and persist ids as Astro", fn_for(it, tw))

    def keyframes(site):
        r = site.get("/t_animate_slide")
        t = with_css(site, r.text)
        return "@keyframes bsSlideFromRight" in t and t.count("@keyframes bsFadeIn") == 1, t[:300]
    su.t("keyframes are in the page once", "Astro ships astroFadeIn/astroSlide* keyframes with the router", "bsSlideFromRight keyframes once", keyframes)

    def plain(site):
        r = site.get("/t_persist")
        return "@keyframes" not in r.text and "view-transition" not in r.text and 'data-bs-persist="bs-p' in r.text, r.text[:300]
    su.t("persist alone adds no CSS", "Astro: persist is only an attribute", "no style, auto id", plain)
    return _cmp.pin_ports([su, nav_suite()])
