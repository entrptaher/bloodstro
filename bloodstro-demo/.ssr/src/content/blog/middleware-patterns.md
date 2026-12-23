---
title: "Middleware Patterns for Content Sites"
description: "Request IDs, security headers, and redirects belong in one place that every route passes through."
pubDate: 2025-02-19
tags: ["server", "architecture"]
---
Middleware is a function that runs around every request. For a mostly static site it does very little, and that is the point. Cross-cutting concerns live in one file rather than being repeated in each page.

## A minimal shape

The function receives the request context and a `next` callback. It can act before calling `next`, inspect or modify the response after, or return early without calling it at all.

```ts
export async function onRequest(context, next) {
  const id = crypto.randomUUID();
  const response = await next();
  response.headers.set("X-Request-Id", id);
  response.headers.set("X-Powered-By", "field-notes");
  return response;
}
```

## Good uses

- Attaching a request identifier for log correlation.
- Setting security headers.
- Authentication checks for a small private section.

## Poor uses

Heavy work such as database queries on every request defeats caching. If the work only matters for one route, do it in that route.

## Static builds

At build time middleware runs once per generated page. Anything that depends on a live request, such as cookies, will not be there, so guard for that.
