# Conformance progress (agent: conformance, ports 4600+ via CONF_PORT_BASE; own port range 4440-4459 is reserved, harness uses CONF_PORT_BASE=4440 by default)

Run: `bash bloodstro/conformance/run.sh` (ONLY=routing,urls ... NOBUILD=1 to reuse out/bloodstro). Writes RESULTS.md, FAILURES.md.

| area (file in areas/) | state |
|---|---|
| render | done (40) |
| routing | done |
| urls (trailing slash, base, build.format, redirects, rewrite, 404) | done |
| styles (scoped, :global, define:vars, hoisted, set:html) | done |
| data (getStaticPaths, paginate) | done |
| markdown, mdx | todo |
| endpoints, middleware | todo |
| http (etag, range, compression, immutable, HEAD/OPTIONS) | todo |
| security | todo |
| load (200 parallel) | todo |
| dev (SSE reload timing) | todo |
| REQUESTS.md posting, final run | todo |
