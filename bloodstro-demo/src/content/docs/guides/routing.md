---
title: "Pages and routes"
description: "File-based routing and the order routes are tried in."
section: "Guides"
order: 1
---

Every file in `src/pages` is a route. Brackets make a segment dynamic.

## Route priority

A static segment beats a parameter, and a single parameter beats a rest parameter, so `routes/about` wins over `routes/[slug]`, which wins over `routes/[...rest]`.

## Dynamic routes

A page with `[slug]` in its name exports `get_static_paths` in static output and reads `ctx.param("slug")`.

:::danger
Two pages that write the same path fail the build when `prerenderConflictBehavior` is `error`.
:::
