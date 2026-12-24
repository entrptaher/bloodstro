---
title: "Configuration"
description: "The keys of bloodstro.config.blood used by this demo."
section: "Reference"
order: 1
---

`bloodstro.config.blood` returns a typed `Config` value.

## Keys used here

- `site`: the origin for canonical links and sitemaps.
- `trailing_slash`: `.Never`, like the Astro twin.
- `view_transitions`: adds the client router.
- `scoped_style_strategy`: `.Attribute`, Astro's default.

## Environment

`env_schema` declares typed variables; the footer reads `PUBLIC_EDITION`.
