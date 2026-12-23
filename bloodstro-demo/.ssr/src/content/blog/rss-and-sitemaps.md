---
title: "RSS and Sitemaps Are Still Worth Shipping"
description: "Two small generated files give readers and crawlers a reliable index of your site."
pubDate: 2025-02-03
tags: ["seo", "content"]
---
Feeds and sitemaps look old fashioned and keep working. Both are generated from the same content list you already render pages from, so the marginal cost is low.

## RSS

An RSS 2.0 feed needs a channel with a title, link, and description, plus one item per post. Each item needs a title, link, publication date, and a description. Use absolute URLs and RFC 822 dates.

```xml
<item>
  <title>Why Static First Still Wins</title>
  <link>https://example.com/blog/why-static-first/</link>
  <pubDate>Mon, 06 Jan 2025 00:00:00 GMT</pubDate>
</item>
```

## Sitemaps

A sitemap lists canonical URLs, optionally with a last modified date. Search engines treat it as a hint, not a command, but it helps them find pages that are poorly linked.

### Common mistakes

- Listing URLs that redirect or return 404.
- Using relative URLs.
- Including pages marked `noindex`.

## Generate, do not hand edit

Both files should be built from the content collection. If a post is added, the feed and sitemap must change in the same build, with no extra step to remember.
