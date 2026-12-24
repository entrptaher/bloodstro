On-demand pages (`export prerender = false`) and server-only source (`ondemand/src`: `actions.blood`). A static build refuses them (as Astro does without an adapter), so they live outside
`src/` and are copied into `src/pages` (and `ondemand/src` into `src`) for server builds only: `scripts/build.sh server` and the demo conformance (`SsrDemo`).
This mirrors the Astro twin, whose `astro.config.mjs` injects the same routes only when `ASTRO_OUTPUT=server`.
