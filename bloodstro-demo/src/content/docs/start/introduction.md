---
title: "Introduction"
description: "What Bloodstro is and what it compiles."
section: "Start here"
order: 1
---

Bloodstro is a site builder with the shape of Astro, written in the Blood language. Pages are `.bstro` files: a frontmatter block of Blood code and an HTML template.

## What gets compiled

Every page, layout and component becomes Blood code. The build compiles it into one program that writes the static files, and in server output that same program answers requests.

## What stays in the browser

Only islands. An island is a component with a `client:*` directive; it ships as WebAssembly and starts when its directive says so.

:::tip[Ship less]
Most pages need no island at all. Start without one and add it where a page must react to the visitor.
:::
