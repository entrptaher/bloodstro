---
title: "Shipping a Content Site: A Checklist"
description: "A short list of things to verify before pointing a domain at a new site."
pubDate: 2025-04-28
tags: ["architecture", "seo"]
---
Launch day goes better with a list. This one is short on purpose.

## Content

1. Every page has a unique title and description.
2. The 404 page exists and returns status 404.
3. Old URLs redirect to their new homes.

## Metadata

Each page should carry a canonical link and OpenGraph tags. Check that the image URLs are absolute.

```html
<link rel="canonical" href="https://example.com/blog/" />
<meta property="og:title" content="Field Notes" />
```

## Performance

- Fingerprinted assets served with long-lived cache headers.
- HTML served with short or revalidated caching.
- Compression enabled for text.

## Operations

Confirm the feed and sitemap are reachable, robots rules are what you intend, and a request to an unknown path does not leak a stack trace.

### After launch

Watch real traffic for a week. Broken links show up in logs faster than in any audit.
