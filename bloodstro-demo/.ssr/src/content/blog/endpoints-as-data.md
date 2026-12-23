---
title: "Endpoints as a Data Layer"
description: "A JSON file generated at build time can power search and widgets without any backend."
pubDate: 2025-03-24
tags: ["javascript", "content"]
---
A route does not have to return HTML. An endpoint returns any response, and for a content site the most useful one is a JSON index of posts.

## A posts index

```ts
export async function GET() {
  const posts = await getAllPosts();
  const body = posts.map((p) => ({
    slug: p.slug,
    title: p.title,
    tags: p.tags,
  }));
  return new Response(JSON.stringify(body), {
    headers: { "Content-Type": "application/json" },
  });
}
```

## Using it from an island

A search widget fetches the index once when the browser is idle, then filters it locally. No server round trip happens per keystroke.

## Keep the payload honest

Include only what the client needs: slug, title, description, tags. Shipping full post bodies turns a small index into a megabyte download.

### Caching

Because the file changes only when the site is rebuilt, it can be cached aggressively. Pair it with a content hash or short max-age plus revalidation.
