# Styles and scripts

## Scoped styles

A `<style>` element in a component applies only to that component. The compiler adds a class
`bs-<hash>` to every element of the component and rewrites each selector to
`selector:where(.bs-<hash>)`, so scoping adds no specificity (Astro's `scopedStyleStrategy: "where"`).
The hash comes from the file, so it is stable between builds.

```bstro file=src/pages/styled.bstro group=scoped
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Styled">
  <h1 class="title">Title</h1>
  <style>
    h1 { color: navy }
    .title:hover { color: red }
  </style>
</Layout>
```

```blood file=bloodstro.config.blood group=scoped
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { inline_stylesheets: "always" }
}
```

```expect
FILE dist/styled/index.html
contains: <h1 class="title bs-
contains: :where(.bs-
contains: color:navy
```

All CSS of a page (global imports first, then each component's scoped rules) is pruned to selectors the
page uses, merged and minified (`cssout`). Small pruned groups are inlined in `<style>`: by default
(`inline_limit: 0`, or `inline_stylesheets: "auto"`) groups under 4096 bytes are inlined, and
`inline_stylesheets: "always"` inlines everything. Otherwise each group links at most two fingerprinted
files, `/_bs/p.<hash>.css` (shared rules plus the group's own rules), with `Cache-Control: immutable` when
served by Bloodstro's server. Scoped rules use `:where(.bs-...)` (specificity 0 for the scope class), and
`scoped_style_strategy` can select `.Class` or `.Attribute` instead. The scope class is not added to `html`,
`head`, `meta`, `title`, `link`, `script` and `style` elements.

## Global styles

Three ways to write unscoped CSS:

- import a stylesheet in the frontmatter: `import "../styles/global.css"` (the starter layout does);
- `<style is:global>` for a whole block;
- `:global(selector)` inside a scoped block.

```bstro file=src/pages/global.bstro group=global
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Global">
  <div class="prose" set:html="<p>from markdown</p>"></div>
  <span class="external">ext</span>
  <style is:global>body { margin: 0 }</style>
  <style>
    .prose > :global(p) { margin: 1px }
    :global(.external) { color: green }
  </style>
</Layout>
```

```sh run in=project prints="body{margin:0}|>p{margin:1px}|.external{color:green}"
mkdir -p src/pages
cat > bloodstro.config.blood <<'CFG'
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { inline_stylesheets: "never" }
}
CFG
cat > src/pages/global.bstro <<'BSTRO'
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Global">
  <div class="prose" set:html="<p>from markdown</p>"></div>
  <span class="external">ext</span>
  <style is:global>body { margin: 0 }</style>
  <style>
    .prose > :global(p) { margin: 1px }
    :global(.external) { color: green }
  </style>
</Layout>
BSTRO
bloodstro build >/dev/null 2>&1
grep -o '/_bs/[^"]*\.css' dist/global/index.html
cat dist/_bs/*.css
```

Pruning matches selectors against the page's static markup tokens, so a class targeted by `:global()` (like
`external` above) must appear in real markup — a class that exists only inside a `set:html` string is pruned.

`:global()` after a descendant space keeps both the space and the left side's scope: `.prose :global(p)`
compiles to `.prose:where(.bs-...) p` (tested in `bloodstro/cli/src/css.blood`).

## CSS variables from the frontmatter: `define:vars`

```bstro file=src/pages/vars.bstro group=vars
---
import Layout from "../layouts/Base.bstro"
let accent = "tomato"
let gap: u64 = 4
---
<Layout title="Vars">
  <p class="v">v</p>
  <style define:vars={{ accent: accent, gap: gap }}>.v { color: var(--accent) }</style>
</Layout>
```

```expect
FILE dist/vars/index.html
contains: style="--accent: tomato;--gap: 4;"
```

Like Astro, `define:vars` on a scoped `<style>` writes each custom property as an inline
`style="--name: value;..."` declaration on the elements of the template that owns the style (everything
except document head content, `html`/`body` included). Variables merge with any existing `style` or
`style={{ ... }}` object on the element, so separate instances can have different values.

## Scripts

A plain `<script>` is hoisted: its text goes into fingerprinted ES modules under `/_bs/`, loaded with
`<script type="module">` in `<head>` (module scripts run after the document is parsed). The same script
used by several components on a page is included once. Relative imports inside scripts are bundled, with
a shared chunk when two pages import the same module (`compiler_scripts`). Plain JavaScript scripts need
no external tool; `<script lang="ts">` / TypeScript in scripts is compiled with esbuild (`$ESBUILD` or
`esbuild` on PATH).

`<script is:inline>` is left exactly where it is.

```bstro file=src/pages/scripts.bstro group=scripts
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Scripts">
  <button id="b">0</button>
  <script>
    const b = document.getElementById("b")
    b.addEventListener("click", () => { b.textContent = String(Number(b.textContent) + 1) })
  </script>
  <script is:inline>window.inlined = true</script>
</Layout>
```

```expect
FILE dist/scripts/index.html
contains: <script type="module" src="/_bs/
contains: <script>window.inlined = true</script>
lacks: getElementById
```

Scripts cannot see frontmatter variables. Pass values through `data-*` attributes, or use
`<script define:vars={{ name: value }}>`, which makes the script inline and prepends `const` declarations
(see [Troubleshooting](troubleshooting.md) for a current bug in its output).

For interactive components with state, use [Islands](islands.md). For a few lines of behavior a
hoisted script or a custom element is smaller than any island.
