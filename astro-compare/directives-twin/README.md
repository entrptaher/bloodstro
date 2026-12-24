Twin for the demo's `/directives` page with Astro's real client directives: a Preact counter (`PCounter.jsx`, the same markup as
the demo's Counter island) behind `client:load`, `client:idle={{timeout}}`, `client:visible={{rootMargin}}`, `client:only="preact"`
and a custom `client:hover` (addClientDirective). It is its own Astro project so the shared `astro-compare/node_modules` does not
change: `./setup.sh` installs it in `~/.cache/bs-demo/astro-directives`; `demo_directives.py` syncs these sources plus the
twin's layout, components and styles before each build.
