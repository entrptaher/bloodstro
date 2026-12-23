---
title: "Theming with CSS Custom Properties"
description: "Light and dark modes that respect the system setting and the visitor's choice, without a framework."
pubDate: 2025-04-02
tags: ["css", "javascript"]
---
Custom properties make themes a matter of swapping a few values. Define colors once on the root and reference them everywhere.

## Tokens

```css
:root {
  --bg: #ffffff;
  --fg: #1a1a1a;
  --accent: #0b5fff;
}
:root[data-theme="dark"] {
  --bg: #111418;
  --fg: #e8eaed;
  --accent: #6ea0ff;
}
```

## Respecting the system

Use the `prefers-color-scheme` media query for the default, and let an explicit choice override it by setting `data-theme` on the root element.

## Avoiding the flash

If the theme is applied after the page paints, a dark mode visitor sees a white flash. Set the attribute from a tiny inline script in the head, before the body is parsed.

```js
const saved = localStorage.getItem("theme");
if (saved) document.documentElement.dataset.theme = saved;
```

## The toggle

The toggle itself is the only interactive piece. Hydrate it on load, since it sits above the fold and visitors expect an immediate response.
