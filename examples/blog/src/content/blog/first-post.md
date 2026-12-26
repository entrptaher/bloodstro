---
title: First post
pubDate: 2025-01-10
description: What a content collection is, and what the build writes for you.
tags: [intro, content]
---

Welcome to **Notebook**, a blog built with Bloodstro content collections.

Every file in `src/content/blog` is a post. The frontmatter is checked against the `Post` struct in
`src/lib/posts.blood`, so a missing `title` fails the build instead of shipping a broken page.

- Typed frontmatter
- One static page per post
- An RSS feed and a sitemap
