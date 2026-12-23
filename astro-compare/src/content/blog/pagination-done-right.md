---
title: "Pagination Done Right"
description: "Stable URLs, honest page counts, and links crawlers can follow."
pubDate: 2025-03-12
tags: ["seo", "architecture"]
---
Pagination is simple arithmetic with several ways to go wrong. A listing of 14 posts at 5 per page is 3 pages, and each page needs its own address.

## URL design

Use `/blog` for the first page and `/blog/page/2` for the next. Do not also serve `/blog/page/1`, because two addresses for one page splits links and confuses crawlers. Redirect it if it must exist.

## Computing pages

```js
const perPage = 5;
const pages = Math.ceil(total / perPage);
const slice = (n) => items.slice((n - 1) * perPage, n * perPage);
```

## What each page needs

- A link to the previous and next pages when they exist.
- A canonical link to itself.
- A page title that includes the page number after the first.

### Sort order

Sort by publication date, newest first, with a tiebreaker on slug. Without a tiebreaker the order of equal dates can change between builds and shuffle posts across pages.

## Static generation

Each page is a static route generated from a function that returns the list of page numbers and the slice of data for each.
