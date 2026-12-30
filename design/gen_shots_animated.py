"""Redraw the two animated showcase captures as crisp animated vector SVGs.

design/shots/islands.webp  -> design/shots/islands.svg   84 frames x 83.33 ms, 7.0 s loop
design/shots/dev-loop.webp -> design/shots/dev-loop.svg  79 frames x 100 ms, 7.9 s loop

Same scene, wording, motion and pacing as the captures, all text outlined with svgkit so no font is needed
at render time. Geometry is measured from the captures (864 CSS px wide, captured at 5/6).
Run: python3 design/gen_shots_animated.py
"""
import os
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
import svgkit as k

SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")

DARK = dict(ground="#0a0a0a", panel="#141414", ink="#f2f2f2", ink2="#a8a8a8", rule="#3a3a3a",
            red="#dc1f3a", redhi="#f4475f", onred="#0a0a0a", link="#f4475f")
LIGHT = dict(ground="#ebe4d1", panel="#dfd6bf", ink="#18130f", ink2="#4d4438", rule="#b7ab92",
             red="#b3132b", redhi="#8f0f22", onred="#f6f0e0", link="#a8112a")

# Each shot carries a still of one moment (`.still`) next to the animation (`.anim`); the animation
# only shows when the reader has not asked for reduced motion.
MOTION = ('.still{display:inline}.anim{display:none}'
          '@media (prefers-reduced-motion:no-preference){.still{display:none}.anim{display:inline}}')

# Set to a time in seconds to emit the scene frozen at that moment, with no animation elements.
FREEZE = None


def n(v, d=2):
    s = ("%." + str(d) + "f") % v
    s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def kt(v):
    s = ("%.5f" % v).rstrip("0").rstrip(".")
    return s or "0"


def vis(spans, dur):
    """Discrete opacity animation for something visible during `spans` (seconds). Returns (opacity, animate)."""
    ev = []
    for t0, t1 in spans:
        ev += [(t0, 1), (t1, 0)]
    ev.sort(key=lambda e: e[0])
    fr = []
    for t, v in ev:
        if fr and fr[-1][0] == t:
            fr[-1] = (t, v)
        else:
            fr.append((t, v))
    if not fr or fr[0][0] > 0:
        fr.insert(0, (0.0, 0))
    fr = [f for f in fr if f[0] < dur]
    return (fr[0][1],
            '<animate attributeName="opacity" dur="%ss" repeatCount="indefinite" calcMode="discrete" '
            'keyTimes="%s" values="%s"/>'
            % (n(dur), ";".join(kt(t / dur) for t, _ in fr), ";".join(str(v) for _, v in fr)))


def shown(frag, spans, dur):
    """Wrap `frag` so it only shows during `spans`; always-visible fragments stay unwrapped."""
    if FREEZE is not None:
        if not any(a <= FREEZE < b for a, b in spans):
            return ""
        return frag if len(spans) == 1 and spans[0] == (0.0, dur) else '<g opacity="1">%s</g>' % frag
    if len(spans) == 1 and spans[0] == (0.0, dur):
        return frag
    o, an = vis(spans, dur)
    return '<g opacity="%d">%s%s</g>' % (o, an, frag)


def faded(frag, points, dur):
    """Linear opacity animation through (time, opacity) points, first at t=0 and last at t=dur."""
    if FREEZE is not None:
        v = points[0][1]
        for (t0, v0), (t1, v1) in zip(points, points[1:]):
            if t0 <= FREEZE <= t1:
                v = v0 if t1 == t0 else v0 + (v1 - v0) * (FREEZE - t0) / (t1 - t0)
        return '<g opacity="%s">%s</g>' % (n(v, 3), frag) if v > 0.001 else ""
    return ('<g opacity="%s"><animate attributeName="opacity" dur="%ss" repeatCount="indefinite" keyTimes="%s" '
            'values="%s"/>%s</g>'
            % (n(points[0][1], 3), n(dur), ";".join(kt(t / dur) for t, _ in points),
               ";".join(n(v, 3) for _, v in points), frag))


def both(still_at, build):
    """Render `build` frozen at `still_at` and animated, as the two halves of one shot."""
    global FREEZE
    try:
        FREEZE = still_at
        still = build()
        FREEZE = None
        anim = build()
    finally:
        FREEZE = None
    return '<style>%s</style><g class="still">%s</g><g class="anim">%s</g>' % (MOTION, still, anim)


_ink = {}


def ink(font_name, s, spacing=0.0):
    """Ink box of `s` at size 1 with the baseline at y=0: (x0, y0, x1, y1)."""
    key = (font_name, s, spacing)
    if key not in _ink:
        f, gs, cmap, upm, hmtx = k.font(font_name)
        sc = 1.0 / upm
        x0 = y0 = 1e9
        x1 = y1 = -1e9
        cx = 0.0
        for ch in s:
            g = cmap.get(ord(ch)) or cmap.get(63)
            if ch != " ":
                bp = BoundsPen(gs)
                gs[g].draw(TransformPen(bp, (sc, 0, 0, -sc, cx, 0)))
                b = bp.bounds
                if b:
                    x0, y0, x1, y1 = min(x0, b[0]), min(y0, b[1]), max(x1, b[2]), max(y1, b[3])
            cx += hmtx[g][0] * sc + spacing
        _ink[key] = (x0, y0, x1, y1)
    return _ink[key]


def text(font_name, s, size, x, y, spacing=0.0, fill=k.INK, anchor="pen"):
    """Outlined text run. anchor: pen (x = pen start), ink (x = ink left edge), mid (x = ink centre)."""
    if anchor != "pen":
        b = ink(font_name, s, spacing)
        x -= (b[0] if anchor == "ink" else (b[0] + b[2]) / 2) * size
    d, adv = k.text_uses(font_name, s, size, x, y, spacing)
    return '<g fill="%s">%s</g>' % (fill, d), x + adv


def wrap(s, cols):
    """Greedy word wrap, the same break points the browser produced in the capture."""
    out, cur = [], ""
    for w in s.split(" "):
        c = (cur + " " + w) if cur else w
        if len(c) <= cols:
            cur = c
        else:
            out.append(cur)
            cur = w
    out.append(cur)
    return out


# ----------------------------------------------------------------------------------------------- islands

ISL_DUR = 7.0
ISL_FRAMES = 84
ISL_W, ISL_H = 720, 416
BODY, PEN = 13.333, 29.8          # body text: 16 CSS px at 5/6, content box x 30..690

NAV = [("HOME", 420.0), ("BLOG", 468.0), ("SEARCH", 515.0), ("ABOUT", 578.0)]
NAV_SIZE, NAV_SP, NAV_BASE = 10.67, 0.14, 36.3

# (first frame, typed query, result set)
QUERY = [(0, "", None), (7, "s", "A"), (9, "st", "A"), (11, "sta", "B"), (12, "stat", "C"),
         (15, "stati", "C"), (17, "static", "C"), (27, "m", "D"), (29, "md", "E"), (31, "mdx", "E")]
ABOUT, FLIP = 41, 70              # the ABOUT page from frame 41, the theme flips at frame 70
RESULT_SPANS = [(7, 11, "A"), (11, 12, "B"), (12, 27, "C"), (27, 29, "D"), (29, 41, "E")]
RESULT_Y, RESULT_PITCH, RESULT_LH = 243.45, 58.4, 21.3
FOOTER_Y, FOOTER_BASE = 278.8, 307.5

POSTS = {
    "mixing": ("Mixing Components and Data in MDX",
               "Using exported values and components together in a single MDX post."),
    "callouts": ("Callouts in MDX: Components Inside Prose",
                 "MDX lets a post import a component and use it between paragraphs, which is useful for "
                 "notes and warnings."),
    "shipping": ("Shipping a Content Site: A Checklist",
                 "A short list of things to verify before pointing a domain at a new site."),
    "weight": ("Measuring Page Weight Honestly",
               "What to count, what to compress, and why the transfer size is not the whole story."),
    "pagination": ("Pagination Done Right",
                   "Stable URLs, honest page counts, and links crawlers can follow."),
    "static": ("Why Static First Still Wins",
               "Pre-rendering pages at build time remains the cheapest way to make a site fast, cacheable, "
               "and boring to operate."),
}
RESULTS = {"A": ["mixing", "callouts", "shipping", "weight"],
           "B": ["pagination", "static"],
           "C": ["static"],
           "D": ["mixing", "callouts", "shipping", "weight"],
           "E": ["mixing", "callouts"]}

P1 = ("Field Notes is a small blog about web performance, content tooling, and the habit of shipping less. "
      "It is written and built by one person and deployed as plain files wherever possible.")
P2 = ("The site uses no client-side framework. Interactive pieces are small islands, loaded only when they "
      "are needed.")
SUBTITLE = "Type to filter posts by title, description, or tag."
FOOTER_RUNS = [("© 2025 field notes. ", None), ("rss ↗", "link"), (" · ", None), ("sitemap ↗", "link")]
DIGITS = [(41, "0"), (47, "1"), (50, "2"), (54, "3"), (58, "4")]
BTN, BTN_Y, BTN_W, BTN_H = ((479.8, "-"), (547.7, "+")), 337.1, 28.7, 24.1
# The still that shows instead of the animation: the search island with "mdx" typed, two results left.
ISL_STILL = 31 * ISL_DUR / ISL_FRAMES + 0.01


def header(th, current, hover):
    out = [k.drop(34.24, 23.7, 16.03, th["red"])]
    out.append(text("anton-400", "FIELD NOTES", 26.2, 57, 42.6, 0.03, th["red"], "ink")[0])
    for name, x in NAV:
        cur = name == current
        out.append(text("bsmono-600", name, NAV_SIZE, x, NAV_BASE, NAV_SP,
                        th["ink"] if cur else th["ink2"], "ink")[0])
        pen = x - ink("bsmono-600", name, NAV_SP)[0] * NAV_SIZE
        adv = k.mono_w(NAV_SIZE, NAV_SP) * len(name)
        if cur:
            out.append('<rect x="%s" y="42.45" width="%s" height="2.5" fill="%s"/>' % (n(pen), n(adv), th["red"]))
        else:
            out.append('<rect x="%s" y="43.33" width="%s" height="1.67" fill="%s"/>' % (n(pen), n(adv), th["rule"]))
    out.append(theme_button(th, hover))
    return "".join(out)


def theme_button(th, hover):
    return ('<rect x="636.5" y="22.9" width="52.7" height="21.8" fill="none" stroke="%s" stroke-width="0.83"/>%s'
            % (th["red"] if hover else th["rule"],
               text("bsmono-600", "THEME", 9.0, 646, 36.75, 0.14, th["ink"] if hover else th["ink2"], "ink")[0]))


def result_block(th, key):
    out = []
    for i, slug in enumerate(RESULTS[key]):
        title, desc = POSTS[slug]
        y1 = RESULT_Y + i * RESULT_PITCH
        y2 = y1 + RESULT_LH
        lines = wrap(title + " - " + desc, 82)
        x = PEN
        for s, col in ((title, th["link"]), (" - ", th["ink"]), (lines[0][len(title) + 3:], th["ink"])):
            frag, x = text("bsmono-400", s, BODY, x, y1, 0.0, col)
            out.append(frag)
        if len(lines) > 1:
            out.append(text("bsmono-400", " ".join(lines[1:]), BODY, PEN, y2, 0.0, th["ink"])[0])
        out.append('<rect x="30" y="%s" width="660" height="1" fill="%s"/>' % (n(y1 + 34.27), th["rule"]))
    return "".join(out)


def footer(th):
    out = ['<rect x="14" y="%s" width="692" height="0.83" fill="%s"/>' % (n(FOOTER_Y), th["rule"])]
    x = 30.4
    for s, col in FOOTER_RUNS:
        frag, x = text("bsmono-400", s, 10.67, x, FOOTER_BASE, 0.0, th[col] if col else th["ink2"])
        out.append(frag)
    return "".join(out)


def counter(th, digits, dur, spans):
    out = [text("bsmono-400", "This counter wires itself up when it scrolls into view:", BODY, PEN, 352.3,
                0.0, th["ink"])[0]]
    for x, glyph in BTN:
        out.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>'
                   % (n(x), n(BTN_Y), n(BTN_W), n(BTN_H), th["red"]))
        out.append(text("bsmono-600", glyph, 14.67, x + BTN_W / 2, 353.64, 0.0, th["onred"], "mid")[0])
    for i, (start, d) in enumerate(digits):
        end = digits[i + 1][0] if i + 1 < len(digits) else spans[1]
        out.append(shown(text("bsmono-600", d, BODY, 527.5, 352.25, 0.0, th["ink"], "mid")[0],
                         [(start, end)], dur))
    return "".join(out)


def about_page(th, dur, spans, hover_fade, digits):
    out = [header(th, "ABOUT", hover_fade == "on")]
    out.append(text("anton-400", "ABOUT", 46.5, 30.3, 126.3, 0.02, th["ink"])[0])
    for i, line in enumerate(wrap(P1, 82)):
        out.append(text("bsmono-400", line, BODY, PEN, 157.2 + i * 21.3, 0.0, th["ink"])[0])
    for i, line in enumerate(wrap(P2, 82)):
        out.append(text("bsmono-400", line, BODY, PEN, 230.4 + i * 21.3, 0.0, th["ink"])[0])
    out.append('<rect x="30" y="296" width="658" height="0.83" fill="%s"/>' % th["rule"])
    out.append(text("bsmono-600", "TRY AN ISLAND", BODY, PEN, 322.8, 0.18, th["ink"])[0])
    out.append(counter(th, digits, dur, spans))
    return "".join(out)


def islands_body():
    W, H = ISL_W, ISL_H
    dur, frames = ISL_DUR, ISL_FRAMES
    f = lambda i: i * dur / frames
    th = DARK
    out = ['<rect width="%d" height="%d" fill="%s"/>' % (W, H, th["ground"])]

    # ---- SEARCH page, frames 0..40
    page = [header(th, "SEARCH", False)]
    page.append(text("anton-400", "SEARCH", 46.5, 30.3, 126.3, 0.02, th["ink"])[0])
    page.append(text("bsmono-400", SUBTITLE, BODY, PEN, 157, 0.0, th["ink"])[0])
    page.append('<rect x="30" y="176" width="2.5" height="39" fill="%s"/>' % th["red"])
    page.append('<rect x="32.5" y="176" width="657.5" height="39" fill="%s"/>' % th["panel"])
    page.append('<path d="M46.5 191.5L50.5 195.25L46.5 199" fill="none" stroke="%s" stroke-width="1.67"/>'
                % th["red"])
    page.append(shown(text("bsmono-400", "Search posts...", BODY, 64, 200.3, 0.0, th["ink2"], "ink")[0],
                      [(0.0, f(7))], dur))
    for i, (start, q, _key) in enumerate(QUERY):
        if not q:
            continue
        nxt = QUERY[i + 1][0] if i + 1 < len(QUERY) else ABOUT
        pen = 64 - ink("bsmono-400", q)[0] * BODY
        page.append(shown(text("bsmono-400", q, BODY, 64, 200.3, 0.0, th["ink"], "ink")[0],
                          [(f(start), f(nxt))], dur))
        caret = '<rect x="%s" y="187.5" width="1.1" height="16.5" fill="%s"/>' % (
            n(pen + len(q) * 8.0 - 0.55), th["redhi"])
        page.append(shown(caret, [(f(start), f(min(start + 6, nxt)))], dur))
    page.append(shown('<rect x="27.83" y="173.83" width="664.34" height="44.17" fill="none" stroke="%s" '
                      'stroke-width="1.67"/>' % th["redhi"], [(f(7), f(ABOUT))], dur))
    page.append(shown('<path d="M666.5 192L673.5 199M673.5 192L666.5 199" fill="none" stroke="%s" '
                      'stroke-width="2"/>' % th["ink"], [(f(7), f(ABOUT))], dur))
    for key in "ABCDE":
        spans = [(f(a), f(b)) for a, b, kk in RESULT_SPANS if kk == key]
        page.append(shown(result_block(th, key), spans, dur))
    for count, spans in ((0, [(0.0, f(7))]), (1, [(f(12), f(27))]),
                         (2, [(f(11), f(12)), (f(29), f(41))])):
        page.append(shown('<g transform="translate(0 %s)">%s</g>' % (n(count * 58.7), footer(th)), spans, dur))
    out.append(shown("".join(page), [(0.0, f(ABOUT))], dur))

    # ---- ABOUT page, dark until frame 70 then light
    dark = [about_page(th, dur, (f(ABOUT), f(FLIP)), "off", [(f(a), d) for a, d in DIGITS])]
    dark.append(shown(theme_button(th, True), [(f(61), f(FLIP))], dur))
    hover = ('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>%s'
             % (n(BTN[1][0]), n(BTN_Y), n(BTN_W), n(BTN_H), th["redhi"],
                text("bsmono-600", "+", 14.67, BTN[1][0] + BTN_W / 2, 353.64, 0.0, th["onred"], "mid")[0]))
    dark.append(faded(hover, [(0.0, 0), (f(47), 0), (f(49), 1), (f(60), 1), (f(62), 0), (dur, 0)], dur))
    out.append(shown("".join(dark), [(f(ABOUT), f(FLIP))], dur))

    light = ['<rect width="%d" height="%d" fill="%s"/>' % (W, H, LIGHT["ground"])]
    light.append(about_page(LIGHT, dur, (f(FLIP), dur), "on", [(f(FLIP), DIGITS[-1][1])]))
    ghost = [header(th, "ABOUT", True)]
    for x, glyph in BTN:
        ghost.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>'
                     % (n(x), n(BTN_Y), n(BTN_W), n(BTN_H), th["red"]))
        ghost.append(text("bsmono-600", glyph, 14.67, x + BTN_W / 2, 353.64, 0.0, th["onred"], "mid")[0])
    light.append(faded("".join(ghost), [(0.0, 1), (f(FLIP), 1), (f(FLIP) + 0.12, 0), (dur, 0)], dur))
    out.append(shown("".join(light), [(f(FLIP), dur)], dur))

    return "".join(out)


def islands():
    return k.svg(ISL_W, ISL_H, both(ISL_STILL, islands_body),
                 title="Islands: search filters posts, then a counter island and the theme toggle",
                 desc="Animated redraw of the islands showcase capture; a still of the search island shows "
                      "when the reader prefers reduced motion.")


# ---------------------------------------------------------------------------------------------- dev-loop

DEV_DUR = 7.9
DEV_FRAMES = 79
DEV_W, DEV_H = 720, 320
# The still that shows instead of the animation: the edited line and the reloaded preview.
DEV_STILL = DEV_DUR - 0.5
CODE = ['---',
        'import Layout from "../layouts/Base.bstro"',
        'let items = ["one", "two", "three"]',
        '---',
        '<Layout title="Hello Bloodstro">',
        '  <h1>Hello Bloodstro</h1>',
        '  <ul>{items.map { i => <li>{i}</li> }}</ul>',
        '</Layout>']
CODE_B = '  <h1>Hello, blood.</h1>'
# The capture's code face is taller than bsmono at the same advance, so the glyphs are scaled up and
# squeezed back onto the 5.62 px grid, then stretched a little vertically about the baseline.
CODE_SIZE, CODE_SP, CODE_YS = 10.5, -0.0646, 1.1
CODE_PEN, CODE_BASE, CODE_PITCH = 12.5, 53.34, 16.8
ITEM_SQUEEZE = 0.844


def dev_loop_body():
    W, H = DEV_W, DEV_H
    dur = DEV_DUR
    fr = dur / DEV_FRAMES
    # The capture opens on an empty editor; start one frame later so a still of frame one shows the whole scene.
    a_end, b_end = 9 * fr, 78 * fr
    out = ['<rect width="%d" height="%d" fill="#0a0a0a"/>' % (W, H)]
    out.append('<rect x="302.33" width="1.67" height="%d" fill="#c02038"/>' % H)
    out.append('<rect x="304" width="416" height="%d" fill="#ffffff"/>' % H)
    out.append('<rect x="12.74" y="12.6" width="149.63" height="17.9" fill="#dc1f3a"/>')
    out.append(text("bsmono-500", "SRC/PAGES/INDEX.BSTRO", 9.9, 19.6, 23.5, 0.0535, "#0a0a0a")[0])

    def code_line(s, i):
        base = CODE_BASE + i * CODE_PITCH
        frag = text("bsmono-400", s, CODE_SIZE, CODE_PEN, base, CODE_SP, "#f2f2f2")[0]
        return ('<g transform="translate(0 %s) scale(1 %s) translate(0 %s)">%s</g>'
                % (n(base), n(CODE_YS), n(-base), frag))

    code = [code_line(line, i) for i, line in enumerate(CODE) if i != 5]
    out.append(shown("".join(code), [(0.0, b_end)], dur))
    out.append(shown(code_line(CODE[5], 5), [(0.0, a_end)], dur))
    out.append(shown(code_line(CODE_B, 5), [(a_end, b_end)], dur))

    # The preview is a sans face in the capture; design/fonts has none, so it is outlined in bsmono and
    # squeezed to the captured width.
    prev = []
    head = text("bsmono-400", "Hello, blood.", 22.7, 306, 50.8, 0.0, "#000000", "ink")[0]
    prev.append('<g transform="translate(306 0) scale(0.806 1) translate(-306 0)">%s</g>' % head)
    for i, word in enumerate(("one", "two", "three")):
        base = (89.4, 106.9, 123.1)[i]
        prev.append('<circle cx="324" cy="%s" r="1.9" fill="#000000"/>' % n((85, 102, 119)[i]))
        prev.append('<g transform="translate(337 0) scale(%s 1) translate(-337 0)">%s</g>'
                    % (n(ITEM_SQUEEZE, 3), text("bsmono-400", word, 11.2, 337, base, 0.0, "#000000",
                                                "ink")[0]))
    out.append(shown("".join(prev), [(0.0, b_end)], dur))

    return "".join(out)


def dev_loop():
    return k.svg(DEV_W, DEV_H, both(DEV_STILL, dev_loop_body),
                 title="Dev loop: editing a page file updates the preview",
                 desc="Animated redraw of the dev-loop showcase capture; a still of the edited page shows "
                      "when the reader prefers reduced motion.")


def main():
    if not os.path.isdir(SHOTS):
        os.makedirs(SHOTS)
    for name, body in (("islands.svg", islands()), ("dev-loop.svg", dev_loop())):
        path = os.path.join(SHOTS, name)
        with open(path, "w") as fh:
            fh.write(body)
        print("%s %.1f KB" % (path, os.path.getsize(path) / 1024.0))


main()
