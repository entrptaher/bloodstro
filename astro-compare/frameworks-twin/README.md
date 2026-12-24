Twin for the demo's framework pages (`bloodstro-demo/frameworks/`): `/react` with `client:only="react"` (@astrojs/react) and
`/tailwind` with @tailwindcss/vite. Its own Astro project so the shared `astro-compare/node_modules` does not change:
`./setup.sh` installs it in `~/.cache/bs-demo/astro-fw` and puts the standalone tailwindcss binary of the same version in
`~/.cache/bs-demo/bin`. `demo_frameworks.py` syncs these sources plus the twin's layout, components, styles and public files.
