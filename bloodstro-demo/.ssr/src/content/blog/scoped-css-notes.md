---
title: "Notes on Scoped CSS"
description: "Component-scoped styles avoid naming collisions without a runtime, if the compiler does its job."
pubDate: 2025-01-22
tags: ["css", "tooling"]
---
Global CSS fails slowly. A selector like `.card` is harmless until a second team adds another `.card` six months later. Scoping fixes this by making a style apply only to markup produced by the component that declared it.

## How scoping is implemented

The compiler adds a short hash attribute or class to every element in the component and rewrites each selector to include it.

```css
/* Authored */
h2 { color: tomato; }

/* Emitted */
h2[data-s-7f3a] { color: tomato; }
```

Because the hash is derived from the component source, it is stable between builds and changes only when the component changes. That keeps long-lived caching intact.

## Escaping scope on purpose

Sometimes a rule must reach into child content, for example to style rendered Markdown. Two escape hatches are common:

1. A `:global()` wrapper around part of a selector.
2. A dedicated global stylesheet for the document typography.

## Specificity

An attribute selector adds specificity equal to a class. A scoped `h2` therefore beats a global `h2`, which is usually what authors want. Be aware of it when overriding third-party styles.

## Keep the global sheet small

One global stylesheet for resets, tokens, and typography is enough. Everything else belongs next to the component that uses it.
