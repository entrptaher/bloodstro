"""Draw the README terminal panel: a trimmed transcript of a real first run (install, build, dev).

Output: design/shots/terminal.svg
Run: python3 design/gen_terminal.py

The lines are verbatim CLI output from a fresh-home run of `npx --yes github:entrptaher/bloodstro`
(new, build, dev --background). Lines the panel skips are marked with a `…` row, the home directory
of that run is written as `~`, and the dev server pid is elided.
"""
import os
import svgkit as k

SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")

GROUND, RULE, INK, INK2, DIM, RED = "#0a0a0a", "#3a3a3a", "#f2f2f2", "#a8a8a8", "#6a6a6a", "#dc1f3a"

W = 720
SIZE, PITCH = 15.0, 23.0
PAD_X, PAD_Y, BAR_H = 26.0, 22.0, 40.0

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
    return k.svg(W, int(h), "".join(out),
                 title="A first run of Bloodstro through npx",
                 desc="Terminal transcript: npx installs the CLI once, creates a site, builds it in about ten "
                      "seconds and starts the dev server.")


def main():
    if not os.path.isdir(SHOTS):
        os.makedirs(SHOTS)
    path = os.path.join(SHOTS, "terminal.svg")
    with open(path, "w") as fh:
        fh.write(terminal())
    print("%s %.1f KB" % (path, os.path.getsize(path) / 1024.0))


main()
