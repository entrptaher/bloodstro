---
title: "Why Static First Still Wins"
description: "Pre-rendering pages at build time remains the cheapest way to make a site fast, cacheable, and boring to operate."
pubDate: 2025-01-06
tags: ["performance", "architecture"]
---
Every request that reaches an application server costs CPU, memory, and a chance to fail. A page rendered once at build time costs none of those after deploy. That is the whole argument for static first, and it has held up for a decade.

## What static buys you

A static file can be served by any web server, cached by any CDN, and verified before it ships. There is no cold start, no database connection pool, and no runtime that can run out of memory under load.

- Time to first byte is bounded by disk and network, not by rendering.
- Rollbacks are a directory swap.
- Security surface shrinks to the file server.

## Where it stops working

Pages that depend on the current user, live inventory, or a request header cannot be fully pre-rendered. The practical answer is a hybrid: render most routes at build time and opt individual routes into server rendering.

```ts
// Opt a single route out of pre-rendering
export const prerender = false;
```

### A rule of thumb

If two visitors should see the same bytes, render once. If they should not, render per request, and keep that route small.

## Build time is the new budget

Static first moves cost from request time to build time. A site with 10,000 pages and a 40 minute build has simply relocated its latency problem. Fast incremental builds matter as much as fast servers.
