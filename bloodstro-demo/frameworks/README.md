Framework shell-out pages: `/react` (a React counter, `components/RCounter.tsx`, with `client:only="react"`, bundled by esbuild)
and `/tailwind` (a page styled with Tailwind CSS 4 through `styles/tailwind.css`, compiled by the standalone `tailwindcss` binary).
They need `node_modules` with react/react-dom and the binary (`TAILWINDCSS` or PATH), so they are not in the main build:
`conformance/areas/demo_frameworks.py` copies `pages/`, `components/` and `styles/` into `src/` of a separate workspace
(`~/.cache/bs-demo/demo-fw`) and links the twin's node_modules. Setup once: `astro-compare/frameworks-twin/setup.sh`.
