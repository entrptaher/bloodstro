"""MDX `export const components = { h1: X, a: Y }`: HTML elements of the document render through the given components.
Astro twin: @astrojs/mdx with the same mapping."""
from lib import *

SUSPECT = "content/src/mdx.blood (components overrides)"

MDX_A = """import H1 from '../components/H1.astro'
import L from '../components/L.astro'
export const components = { h1: H1, a: L }

# Hello

Some [link](/x) and *em*.

## Sub
"""
MDX_B = MDX_A.replace(".astro", ".bstro")
H1_A = '<h1 class="big" id={Astro.props.id}><slot /></h1>\n'
L_A = '---\nconst { href } = Astro.props;\n---\n<a class="lnk" href={href}><slot /></a>\n'
H1_B = '---\nstruct Props { id: str = "" }\nlet { id } = props\n---\n<h1 class="big" id={id}><slot /></h1>\n'
L_B = '---\nstruct Props { href: str = "#" }\nlet { href } = props\n---\n<a class="lnk" href={href}><slot /></a>\n'


def suites():
    tw = Twin("cmdx")
    tw.build({"../astro.config.mjs": "import mdx from '@astrojs/mdx';\nexport default { devToolbar: { enabled: false }, integrations: [mdx()] }\n",
              "components/H1.astro": H1_A, "components/L.astro": L_A}, {"m": (".mdx", MDX_A)})
    files = {"src/pages/m.mdx": MDX_B, "src/components/H1.bstro": H1_B, "src/components/L.bstro": L_B}
    su = Suite(Site("content-mdx", files, output="static"), "content_mdx", SUSPECT)

    def body(t):
        m = re.search(r"(<h1.*?)(?:</body>|$)", t, re.S)
        if not m:
            return None
        t = re.sub(r">\s+<", "><", re.sub(r"\s+", " ", m.group(1)).strip())

        def sort_attrs(mm):
            attrs = sorted(re.findall(r'[\w-]+="[^"]*"', mm.group(2)))
            return "<%s %s>" % (mm.group(1), " ".join(attrs))
        # attribute order of component output is a compiler matter, not an MDX one
        return re.sub(r"<(\w+)((?: [\w-]+=\"[^\"]*\")+)>", lambda mm: sort_attrs(re.match(r"<(\w+)(.*)>", mm.group(0))), t)

    def same(s):
        o = s.get("/m")
        a = tw.pages.get("m")
        if a is None:
            return False, "Astro twin did not build: " + tail(tw.log, 500)
        ob, ab = body(o.text), body(a)
        return ob is not None and ob == ab, "ours=%s astro=%s" % (ob, ab)
    su.t("mdx components: h1 and a render through the exported components like Astro", "docs.astro.build/en/guides/integrations-guide/mdx/#assigning-custom-components-to-html-elements",
         "same HTML as Astro", same)
    return [su]
