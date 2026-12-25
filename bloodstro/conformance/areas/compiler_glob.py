"""Compiler: `import.meta.glob` and `?raw`/`?url` imports. Astro 7.5.3 (Vite) is the oracle for glob keys and raw text;
Bloodstro's frontmatter spelling is `import_glob(...)`, `import_glob_raw(...)`, `import x from "f?raw"`, `import_raw`, `import_url`."""
from lib import *
import _cmp

DATA = {"data/a.txt": "alpha\n", "data/b.txt": "beta & <b>\n", "data/sub/c.txt": "gamma\n", "data/skip.md": "no\n",
        "data/pic.svg": "<svg xmlns='http://www.w3.org/2000/svg'/>\n",
        "styles/i.css": "/* c */\n.a { color: red; padding: 0 10px; }\n.b { margin: 1px 2px; }\n"}
SA = dict(DATA)
SB = {"src/" + k: v for k, v in DATA.items()}

ITEMS = [
    dict(id="glob_keys",
         front_astro='const keys = Object.keys(import.meta.glob("../data/*.txt")).sort();',
         front_blood='let keys = import_glob("../data/*.txt")',
         astro="<p>{keys.join(',')}</p>", blood='<p>{std.text.join(keys, ",")}</p>',
         cite="docs.astro.build/en/guides/imports/#importmetaglob: keys are the matched paths as written, relative to the file"),
    dict(id="glob_deep_braces",
         front_astro='const keys = Object.keys(import.meta.glob("../data/**/*.{txt,md}")).sort();',
         front_blood='let keys = import_glob("../data/**/*.{txt,md}")',
         astro="<p>{keys.join(',')}</p>", blood='<p>{std.text.join(keys, ",")}</p>'),
    dict(id="glob_raw_text",
         front_astro='const files = import.meta.glob("../data/*.txt", { query: "?raw", import: "default", eager: true });\nconst texts = Object.keys(files).sort().map((k) => files[k]);',
         front_blood='let texts = import_glob_raw("../data/*.txt")',
         astro="<ul>{texts.map((t) => <li>{t}</li>)}</ul>", blood="<ul>{texts.map { t => <li>{t}</li> }}</ul>",
         cite="import.meta.glob with query ?raw, eager: file text in key order"),
    dict(id="glob_root_relative",
         front_astro='const keys = Object.keys(import.meta.glob("/src/data/*.txt")).sort();',
         front_blood='let keys = import_glob("/src/data/*.txt")',
         astro="<p>{keys.join(',')}</p>", blood='<p>{std.text.join(keys, ",")}</p>',
         cite="a pattern starting with / is relative to the project root"),
    dict(id="import_raw_statement",
         front_astro='import t from "../data/a.txt?raw";', front_blood='import t from "../data/a.txt?raw"',
         astro="<pre>{t}</pre>", blood="<pre>{t}</pre>", cite="docs.astro.build/en/guides/imports/#additional-asset-types: ?raw"),
    dict(id="import_raw_call", front_astro='import t from "../data/b.txt?raw";', front_blood='let t = import_raw("../data/b.txt")',
         astro="<pre>{t}</pre>", blood="<pre>{t}</pre>"),
    dict(id="import_url_statement", front_astro="", front_blood='import u from "../data/pic.svg?url"',
         astro="<p>x</p>", blood="<p>{u.starts_with(\"/_bs/pic.\") && u.ends_with(\".svg\")}</p>",
         expect="<p>true</p>", cite="?url gives the fingerprinted public URL of the copied file (Astro: /_astro/pic.<hash>.svg)"),
    dict(id="import_inline_css", front_astro='import css from "../styles/i.css?inline";', front_blood='import css from "../styles/i.css?inline"',
         astro="<p>{css}</p>", blood="<p>{css}</p>",
         expect="<p>.a{color:red;padding:0 10px}.b{margin:1px 2px}</p>",
         cite="docs.astro.build/en/guides/imports/#inlining-styles: ?inline exports the minified CSS string, no stylesheet link"),
]


def suites():
    return _cmp.pin_ports(twin_suites("compiler_glob", "cglob", SA, SB, ITEMS, suspect="cli/src/assetimport.blood, gen.blood"))
