---
title: "Islands Architecture, Explained Without Hype"
description: "How shipping HTML by default and hydrating only interactive regions keeps JavaScript budgets under control."
pubDate: 2025-01-14
tags: ["javascript", "performance", "architecture"]
---
Most of a content page is not interactive. A heading never needs to run code. Islands architecture takes that observation seriously: the server renders the full page as HTML, and only the small regions that need behavior receive JavaScript.

## The mechanics

Each island is rendered to HTML on the server and wrapped in a marker element that records which component it is and what props it received. A tiny loader in the browser finds the markers and, at the right moment, loads the component code and attaches it to the existing markup.

```html
<site-island component="Counter" client="visible" props='{"start":0}'>
  <button>Count: 0</button>
</site-island>
```

## Choosing when to hydrate

| Strategy | Hydrates when | Good for |
| --- | --- | --- |
| load | Immediately on page load | Theme toggles, above-the-fold controls |
| idle | The browser reports idle time | Search boxes, secondary widgets |
| visible | The element enters the viewport | Counters, comments, carousels |
| media | A media query matches | Mobile-only menus |

## The cost model

The rest of the page ships zero JavaScript. If a page has one island of 2 KB, the page carries 2 KB plus the loader. Compare that with a single-page application that must download the router, the framework, and every component before showing anything useful.

## Pitfalls

Islands cannot share state through a parent component, because there is no shared parent at runtime. Use the URL, local storage, or a small event bus when two islands must coordinate.
