Twin for the demo's framework pages (`bloodstro-demo/frameworks/`): `/react` with `client:only="react"`
(@astrojs/react, `src/components/RCounter.tsx`) and `/tailwind` with @tailwindcss/vite (`src/styles/tailwind.css`). It is a
separate Astro project, so the shared `astro-compare/node_modules` does not change: `./setup.sh` installs it in a workspace
outside this repository (pass a directory as the first argument or set `BS_DEMO_WS`), puts the standalone `tailwindcss`
binary of the same version next to it, and the layout, components, styles and public files are synced from `astro-compare`
before each build.
