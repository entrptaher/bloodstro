---
title: "Syntax Highlighting at Build Time"
description: "Highlighting code on the server removes a client-side library and avoids a flash of unstyled code."
pubDate: 2025-03-02
tags: ["tooling", "css"]
---
Client-side highlighters download a grammar, scan the page, and rewrite the DOM. That is JavaScript spent on text that never changes. A build-time highlighter does the same work once.

## What the output looks like

The highlighter tokenizes the code and wraps each token in a span with an inline color or a class. The browser needs only CSS.

```rust
fn fibonacci(n: u32) -> u64 {
    match n {
        0 => 0,
        1 => 1,
        _ => fibonacci(n - 1) + fibonacci(n - 2),
    }
}
```

## Themes

A single theme is simplest. Two themes for light and dark mode can be supported with CSS variables so the page does not need to re-render when the visitor toggles.

## Cost

Loading grammars is the expensive part of a build. Load only the languages your content uses, and reuse one highlighter instance across all files.

```bash
# Count fenced languages used in the content directory
grep -rhoE '^```[a-z]+' src/content | sort | uniq -c
```
