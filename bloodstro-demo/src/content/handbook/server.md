---
title: "Server output"
description: "Choose which pages run per request and which become files."
order: 9
---

## Build the server edition

Stop the static preview first if it already uses this port. From the demo directory, run the build and start the binary.

```bash
scripts/build.sh server
./dist/server --port 4440
```

The build script stages a copy under `.ssr` and overlays `ondemand/pages`, `ondemand/src` and the database definitions. Edit the sources under `ondemand` because the next build replaces the staged files.

## Find a prerendered page

Look for `dist/client/atlas/water/index.html`. The atlas route declares `export prerender = true`. The handbook JSON endpoint uses the corresponding Blood declaration.

```blood
pub const prerender: bool = true
```

Both can read project files during the build. When a visitor opens a chapter or starts a search, the server can send the finished files directly.

## Inspect a request

Open `/middleware` on the running server. Compare the chain on the page with `src/middleware.blood`. The timer wraps the request ID and cookie checks. Inspect the response headers for `X-Request-Id` and `Server-Timing`.

The demo’s `bs_user` cookie is a visitor-controlled input used to illustrate branching. Anyone can set it. Keep private data out of this demonstration.
