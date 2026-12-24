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

```expect
FILE dist/styled/index.html
contains: <h1 class="title bs-
lacks: <style>
contains: <link rel="stylesheet" href="/_bs/
```

All CSS of a page (global imports first, then each component's scoped rules) is merged, minified and
written to one fingerprinted file `/_bs/<hash>.css`, linked from `<head>`. Fingerprinted files are served
with `Cache-Control: immutable`. To inline small stylesheets instead, set `inline_limit` (bytes) in the
[config](configuration.md). The class is not added to `html`, `head`, `meta`, `title`, `link`, `script`
and `style` elements.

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
  <style is:global>body { margin: 0 }</style>
  <style>
    .prose > :global(p) { margin: 1px }
    :global(.external) { color: green }
  </style>
</Layout>
```

```sh run in=project prints="body{margin:0}|.prose:where(.bs-|>p{margin:1px}|.external{color:green}"
mkdir -p src/pages
cat > src/pages/global.bstro <<'BSTRO'
---
import Layout from "../layouts/Base.bstro"
---
<Layout title="Global">
  <div class="prose" set:html="<p>from markdown</p>"></div>
  <style is:global>body { margin: 0 }</style>
  <style>
    .prose > :global(p) { margin: 1px }
    :global(.external) { color: green }
  </style>
</Layout>
BSTRO
bloodstro build >/dev/null 2>&1
css=$(grep -o '/_bs/[0-9a-f]*\.css' dist/global/index.html)
cat "dist$css"
```

Known bug: `:global()` directly after a descendant space (`.prose :global(p)`) currently drops the space
(see [Troubleshooting](troubleshooting.md)); use a child combinator or put the class on the element.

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
contains: <style>:root{--accent:tomato;--gap:4;}</style>
```

Unlike Astro, the custom properties are set on `:root`, not on the component's elements, so two
instances with different values share one value.

## Scripts

A plain `<script>` is hoisted: its text goes into one fingerprinted module `/_bs/<hash>.js`, loaded with
`<script type="module">` in `<head>` (module scripts run after the document is parsed). The same script
used by several components on a page is included once. There is no bundler: imports inside the script
are not resolved, so write self-contained code or import absolute URLs.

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
