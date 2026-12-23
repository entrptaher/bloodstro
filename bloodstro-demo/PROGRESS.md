# Demo progress

Build: `scripts/build.sh static` (dist/) or `scripts/build.sh server` (dist/server + dist/client). Checks: `test/routes.sh BASE [static|server]`,
`test/islands.py BASE` (Playwright, venv `../bloodstro/islands/.venv`), `python3 scripts/compare.py` (text/head parity against the Astro twin's dist-static).

| Route | Status | Proof |
|---|---|---|
| `/`, `/about`, `/blog`, `/blog/page/2`, `/blog/page/3`, `/search`, `/404` | done | `test/routes.sh`: `curl -s localhost:PORT/blog/page/2 \| grep "Page 2 of 3"` |
| `/blog/[slug]` (12 md) | done | `curl -s localhost:PORT/blog/islands-explained \| grep 'aria-label="Table of contents"'` |
| `/blog/callouts-in-mdx` | done | `curl -s .../blog/callouts-in-mdx \| grep 'class="callout info'` |
| `/blog/mixing-components-and-data` | partial: Callout works, `<ul>` shown as text (FRAMEWORK_BUGS #1, #2) | `curl -s .../blog/mixing-components-and-data \| grep '&lt;ul&gt;'` |
| `/tags/[tag]` (9 tags) | done | `curl -s .../tags/css \| grep "Tag: css"` |
| `/rss.xml`, `/sitemap.xml`, `/api/posts.json` | done | `curl -s .../rss.xml \| head -3` |
| redirect `/posts/*` | server: 301; static: missing (BUGS #6) | `curl -sI .../posts/why-static-first` |
| middleware headers | server only | `curl -sI .../blog \| grep -i x-powered-by` |
| islands: Counter visible, ThemeToggle load, Search idle | done, Playwright passes (static and server) | `test/islands.py` |
