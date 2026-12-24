# docs progress

Proof for every item: `bash bloodstro/docs/check.sh` (exit 1 on any failing snippet). Harness notes: all snippets run in
one project path (~/.cache/bloodstro-docs/project) with a private store, because a store accepts only one project path
(REQUESTS.md); temp files live in ~/.cache/bloodstro-docs (the /tmp tmpfs has a per-user quota); builds run `nice -n 10`.

- [done] check.sh / check.py harness (file= groups, expect FILE/GET/EXISTS, fails=, sh run, from= fixtures); sensitivity-tested with a deliberately wrong page
- [done] guides: getting-started, routing, components, layouts, styles-and-scripts, islands, content-collections,
  markdown-mdx, endpoints, middleware, redirects, built-in-components, configuration, rendering, deployment
  (nginx, binary, docker all executed), migrating-from-astro, troubleshooting, parity (91 rows, counts checked by a snippet)
- [done] docs/README.md index, bloodstro/README.md
- [done] framework bugs filed to REQUESTS.md [to:core-fix]: store branch, :global space, define:vars script, inline_limit one-line,
  MDX heading id, 0600 file modes / server I/O error, trap kills server, [a]-[b] route conflict, no 500 page
- Last full run: see bottom.
