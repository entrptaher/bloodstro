Framework shell-out pages, not part of the main build: `/react` (`pages/react.bstro` renders `components/RCounter.tsx`
with `client:only="react"`, bundled by esbuild) and `/tailwind` (`pages/tailwind.bstro`, styled by `styles/tailwind.css` and
compiled by the standalone `tailwindcss` binary). They need `node_modules` with react and react-dom and that binary
(`TAILWINDCSS` or `PATH`), so the pages, components and styles are copied into the `src/` of a separate workspace with the
twin's `node_modules` linked in. Prepare that workspace once with `astro-compare/frameworks-twin/setup.sh`; the comparison
with the Astro twin runs in `bloodstro/conformance/areas/demo_frameworks.py`.
