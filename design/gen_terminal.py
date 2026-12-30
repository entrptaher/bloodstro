"""Draw the README terminal panel: a trimmed transcript of a real first run (install, build, dev).

Output: design/shots/terminal.svg
Run: python3 design/gen_terminal.py

The lines are verbatim CLI output from a fresh-home run of `npx --yes github:entrptaher/bloodstro`
(new, build, dev --background). Lines the panel skips are marked with a `…` row, the home directory
of that run is written as `~`, and the dev server pid is elided.

The panel replays the transcript: each command types on, its output rows follow one by one, then it
holds and loops. The replay is a `.anim` group that only shows when the reader has not asked for
reduced motion, and every cover in it is invisible without SMIL, so anything else shows the plain
transcript.
"""
import os
import svgkit as k

SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")

GROUND, RULE, INK, INK2, DIM, RED = "#0a0a0a", "#3a3a3a", "#f2f2f2", "#a8a8a8", "#6a6a6a", "#dc1f3a"

W = 720
SIZE, PITCH = 15.0, 23.0
PAD_X, PAD_Y, BAR_H = 26.0, 22.0, 40.0

# Replay pacing in seconds: wait before the first prompt, typing speed, rest after a command is
# entered, delay between output rows, and how long the finished transcript holds before looping.
LEAD, CPS, PAUSE, STEP, HOLD = 0.5, 26.0, 0.4, 0.14, 3.0

MOTION = ('.anim{display:none}'
          '@media (prefers-reduced-motion:no-preference){.anim{display:inline}}')

# kind: cmd = prompt and command, out = output, key = output worth reading, dim = elision, gap = blank row
LINES = [
    ("cmd", "npx --yes github:entrptaher/bloodstro new my-site"),
    ("out", "Installing Bloodstro, this happens once..."),
    ("out", "Installing the Blood toolchain..."),
    ("out", "Downloading blood 0.0.19 (linux-x86_64) from anomalyco/blood..."),
    ("dim", "…"),
    ("out", "Fetching the framework tree of v0.1.0..."),
    ("out", "Fetching the compiler's packages so the first build is quick..."),
    ("out", "pkg: 11 verified dependencies"),
    ("dim", "…"),
    ("out", "created my-site (minimal template). Next: cd my-site && bloodstro dev"),
    ("gap", ""),
    ("cmd", "npx --yes github:entrptaher/bloodstro build"),
    ("out", "  200 / -> index.html (797 bytes)"),
    ("out", "prerendered 1 files into ~/my-site/dist"),
    ("dim", "…"),
    ("key", "build complete in 10080 ms"),
    ("gap", ""),
    ("cmd", "npx --yes github:entrptaher/bloodstro dev --background"),
    ("key", "Dev server running at http://localhost:4321/ (pid …)"),
]


def kt(v):
    s = ("%.5f" % v).rstrip("0").rstrip(".")
    return s or "0"


def run(font_name, s, x, y, fill):
    d, adv = k.text_uses(font_name, s, SIZE, x, y)
    return '<g fill="%s">%s</g>' % (fill, d), adv


def row(kind, s, y):
    if kind == "gap":
        return ""
    if kind == "cmd":
        frag, adv = run("bsmono-500", "$", PAD_X, y, RED)
        body, _ = run("bsmono-500", s, PAD_X + adv + k.mono_w(SIZE), y, INK)
        return frag + body
    if kind == "key":
        return run("bsmono-500", s, PAD_X, y, INK)[0]
    return run("bsmono-400", s, PAD_X, y, DIM if kind == "dim" else INK2)[0]


def schedule():
    """Per drawn row: (index, appear, typed end) in seconds, and the loop length."""
    plan, t = [], LEAD
    for i, (kind, s) in enumerate(LINES):
        if kind == "gap":
            continue
        if kind == "cmd":
            plan.append((i, t, t + len(s) / CPS))
            t += len(s) / CPS + PAUSE
        else:
            plan.append((i, t, t))
            t += STEP
    return plan, round(plan[-1][2] + HOLD, 2)


def anim(attr, dur, times, values, discrete=False):
    mode = ' calcMode="discrete"' if discrete else ""
    return ('<animate attributeName="%s" dur="%ss" repeatCount="indefinite"%s keyTimes="%s" values="%s"/>'
            % (attr, k.f2(dur), mode, times, values))


def replay(plan, dur, first):
    """Covers that hide each row until its turn, plus a caret that rides the typing edge.

    Covers and carets are ground-coloured or invisible without SMIL, so a renderer that ignores
    animation shows the whole transcript instead of an empty panel.
    """
    left, right = PAD_X - 6.0, W - 8.0
    out = []
    for i, t0, t1 in plan:
        kind, s = LINES[i]
        y = first + i * PITCH - 16.0
        if kind != "cmd":
            out.append(f'<rect x="{k.f2(left)}" y="{k.f2(y)}" width="{k.f2(right - left)}" '
                       f'height="{k.f2(PITCH)}" fill="{GROUND}" opacity="0">'
                       + anim("opacity", dur, f"0;{kt(t0 / dur)};1", "1;0;0", True) + "</rect>")
            continue
        pen = PAD_X + 2 * k.mono_w(SIZE)
        end = pen + len(s) * k.mono_w(SIZE)
        out.append(f'<rect x="{k.f2(left)}" y="{k.f2(y)}" width="{k.f2(pen - 2 - left)}" '
                   f'height="{k.f2(PITCH)}" fill="{GROUND}" opacity="0">'
                   + anim("opacity", dur, f"0;{kt(t0 / dur)};1", "1;0;0", True) + "</rect>")
        times = f"0;{kt(t0 / dur)};{kt(t1 / dur)};1"
        out.append(f'<rect x="{k.f2(end)}" y="{k.f2(y)}" width="0" height="{k.f2(PITCH)}" fill="{GROUND}">'
                   + anim("x", dur, times, f"{k.f2(pen - 2)};{k.f2(pen - 2)};{k.f2(end)};{k.f2(end)}")
                   + anim("width", dur, times, f"{k.f2(right - pen + 2)};{k.f2(right - pen + 2)};0;0")
                   + "</rect>")
        out.append(f'<rect x="{k.f2(end)}" y="{k.f2(y + 3.5)}" width="8.5" height="16.5" fill="{INK}" '
                   f'opacity="0">'
                   + anim("x", dur, times, f"{k.f2(pen)};{k.f2(pen)};{k.f2(end)};{k.f2(end)}")
                   + anim("opacity", dur, f"0;{kt(t0 / dur)};{kt((t1 + 0.25) / dur)};1", "0;1;0;0", True)
                   + "</rect>")
    return "".join(out)


def terminal():
    first = BAR_H + PAD_Y + 12.0
    last = first + (len(LINES) - 1) * PITCH
    h = last + PAD_Y + 4.0
    out = ['<rect x="0.5" y="0.5" width="%s" height="%s" rx="12" fill="%s" stroke="%s"/>'
           % (k.f2(W - 1), k.f2(h - 1), GROUND, RULE)]
    out.append('<line x1="1" y1="%s" x2="%s" y2="%s" stroke="%s"/>' % (k.f2(BAR_H), W - 1, k.f2(BAR_H), RULE))
    for i in range(3):
        out.append('<circle cx="%s" cy="%s" r="5" fill="%s"/>' % (k.f2(26 + i * 18), k.f2(BAR_H / 2), RULE))
    label, adv = k.text_uses("bsmono-600", "QUICKSTART", 10.5, 0, 0, 0.12)
    x0 = W - PAD_X - adv - 16
    out.append('<rect x="%s" y="%s" width="%s" height="18" fill="%s"/>'
               % (k.f2(x0), k.f2(BAR_H / 2 - 9), k.f2(adv + 16), RED))
    out.append('<g transform="translate(%s %s)" fill="%s">%s</g>'
               % (k.f2(x0 + 8), k.f2(BAR_H / 2 + 3.6), GROUND, label))
    for i, (kind, s) in enumerate(LINES):
        out.append(row(kind, s, first + i * PITCH))
    plan, dur = schedule()
    out.append("<style>%s</style>" % MOTION)
    out.append('<g class="anim">%s</g>' % replay(plan, dur, first))
    return k.svg(W, int(h), "".join(out),
                 title="A first run of Bloodstro through npx",
                 desc="Terminal transcript: npx installs the CLI once, creates a site, builds it in about ten "
                      "seconds and starts the dev server. It replays the transcript unless the reader "
                      "prefers reduced motion.")


def main():
    if not os.path.isdir(SHOTS):
        os.makedirs(SHOTS)
    path = os.path.join(SHOTS, "terminal.svg")
    with open(path, "w") as fh:
        fh.write(terminal())
    print("%s %.1f KB" % (path, os.path.getsize(path) / 1024.0))


main()
