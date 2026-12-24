"""Build: template whitespace exactly like Astro 7.5.3's default `compressHTML: "jsx"` (@astrojs/compiler-rs 0.6.0).
The same pages are built by a real Astro twin and by `bloodstro build`, static and on demand; the body of every page
must be identical bytes. Covers element text (newline runs dropped, runs without a newline kept, tabs, \\r\\n, nbsp,
em space), text next to expressions and comments, <pre>/<textarea>/<code>, is:raw, component, <Fragment> and custom
element children (kept as written), slot fallback, svg text and the document's own whitespace."""
from lib import *

AREA = "build_compress"
SUSPECT = "cli/src/codegen.blood (compress_text, compress_component_text; patch cli/scripts/patches/codegen-compress-jsx.py), cli/src/post.blood (minify_html_dir)"

# name -> page body (same text for .astro and .bstro); `{x}` is the frontmatter string "X"
CASES = [
    ("newline-runs", "<p>\n    ssr   spaces\n  </p>\n  <span>a</span> <b>b</b>\n  x  <i>y</i>  z\n"),
    ("lines", "<p>a\n  b\n\n  c</p><p> a </p><p>a  \n  </p><p>a\n\n</p><p>\n\nb</p>"),
    ("tabs", "<p>\ta\t</p><p>a\t\tb \t c</p>"),
    ("crlf", "<p>a\r\n  b</p><div>\r\n  c \r\n</div>"),
    ("nbsp", "<p>&nbsp;a\u00a0  b</p><p>a\u2003 \n b</p>"),
    ("expr", "<p>{x} {x}</p><p>{x}\n {x}</p><p>a {x} b</p><p>\n  a {x}\n  b\n</p>"),
    ("comment", "<p>  <!-- c -->  x</p>"),
    ("pre", "<pre>\n a  b \n</pre><textarea>\n a  b\n</textarea><code> a\n  b </code>"),
    ("raw", "<div is:raw>  a \n  b </div>"),
    ("component", "<C>\n  hi  \n</C><C>  a  b </C><C><b>x</b>\n  y\n</C><C>\n  <b>x</b>\n  <i>z</i>\n</C><C><b>x</b>  <i>z</i></C><C><p>\n a \n</p>\n</C>"),
    ("component-inline", "<p><C/>  x\n y</p><div><C/>\n  <C/></div>"),
    ("fragment", "<Fragment>\n a \n</Fragment><p><Fragment>  b  </Fragment></p>"),
    ("custom-element", "<custom-el>\n a \n</custom-el>"),
    ("svg", "<svg>\n <text> a \n</text>\n</svg>"),
]

DOC = "<html>\n<head>\n<title> T </title>\n</head>\n<body>\n%s\n</body>\n</html>\n"
COMP = "<slot />\n"


def astro_page(body):
    return "---\nimport C from '../components/C.astro'\nconst x = 'X'\n---\n" + DOC % body


def bstro_page(body):
    return "---\nimport C from \"../components/C.bstro\"\nlet x = \"X\"\n---\n" + DOC % body


def astro_twin():
    d = os.path.join(TMP, "astro-build-compress")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "src", "pages"))
    os.makedirs(os.path.join(d, "src", "components"))
    link_node_modules(ASTRO_DIR + "/node_modules", os.path.join(d, "node_modules"))
    open(os.path.join(d, "package.json"), "w").write('{"name":"twin","type":"module"}')
    open(os.path.join(d, "astro.config.mjs"), "w").write(
        "import { defineConfig } from 'astro/config';\nexport default defineConfig({ devToolbar: { enabled: false } });\n")
    open(os.path.join(d, "src", "components", "C.astro"), "w").write(COMP)
    for name, body in CASES:
        open(os.path.join(d, "src", "pages", name + ".astro"), "w", newline="").write(astro_page(body))
    r = subprocess.run(["node_modules/.bin/astro", "build"], cwd=d, env=ENV, capture_output=True, text=True, timeout=300)
    return d, r.stdout + r.stderr


def body_of(html):
    """From `<body>` to `</html>` (the head holds generator/asset lines that differ for other reasons)."""
    if html is None:
        return None
    i = html.find("<body")
    return html[i:] if i >= 0 else html


def files():
    f = {"src/components/C.bstro": COMP}
    for name, body in CASES:
        f["src/pages/%s.bstro" % name] = bstro_page(body)
    return f


def suites():
    twin_dir, twin_log = astro_twin()

    def theirs(name):
        p = os.path.join(twin_dir, "dist", name, "index.html")
        return open(p, newline="").read() if os.path.exists(p) else None

    st = Suite(Site("build-compress", files(), output="static"), AREA, SUSPECT)
    sv = Suite(Site("build-compress-ssr", files(), output="server"), AREA, SUSPECT)

    def same_static(name):
        def fn(s):
            a = body_of(theirs(name))
            if a is None:
                return False, "Astro twin wrote no %s: %s" % (name, tail(twin_log, 400))
            o = s.file("dist/%s/index.html" % name)
            ours = body_of(o.decode()) if o is not None else None
            return ours == a, "ours =%r\nastro=%r" % (ours, a)
        return fn

    def same_ssr(name):
        def fn(s):
            a = body_of(theirs(name))
            if a is None:
                return False, "Astro twin wrote no %s: %s" % (name, tail(twin_log, 400))
            r = s.get("/" + name)
            ours = body_of(r.text) if r.status == 200 else None
            return ours == a, "status %s\nours =%r\nastro=%r" % (r.status, ours, a)
        return fn

    for name, body in CASES:
        st.t("static %s: body equals Astro compressHTML jsx" % name, "compressHTML defaults to \"jsx\" (compiler-rs compact: jsx)",
             "identical bytes from <body> on", same_static(name))
        sv.t("on demand %s: body equals Astro compressHTML jsx" % name, "on-demand pages render the same compressed template",
             "identical bytes from <body> on", same_ssr(name))
    return [st, sv]
