Twin for the demo's `/directives` page with Astro's own client directives: a Preact counter
(`src/components/PCounter.jsx`, the same markup as the demo's Counter island) behind `client:load`,
`client:idle={{timeout}}`, `client:visible={{rootMargin}}`, `client:only="preact"` and a custom `client:hover`
(`src/directives/hover.js`). It is a separate Astro project, so the shared `astro-compare/node_modules` does not change:
`./setup.sh` installs it in a workspace outside this repository (pass a directory as the first argument or set
`BS_DEMO_WS`), and the layout, components, styles and public files are synced from `astro-compare` before each build.
