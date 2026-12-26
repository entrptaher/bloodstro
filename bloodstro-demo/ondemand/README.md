On-demand pages (`export prerender = false`) and server-only source. A static build does not take them, as Astro needs an
adapter for the same routes, so they stay outside `src/` and are copied in for server builds only: `scripts/build.sh server`
and the conformance checks that build the demo with `output: .Server` copy `ondemand/pages` into `src/pages`, `ondemand/src`
into `src` (`actions.blood`, the guestbook library and the sitemap library of the server build) and `ondemand/db` into `db`
(the guestbook schema and seed). The Astro twin injects the same routes from `astro.config.mjs` when `ASTRO_OUTPUT=server`.
