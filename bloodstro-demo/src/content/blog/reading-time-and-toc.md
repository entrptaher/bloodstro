---
title: "Reading Time and Table of Contents from Markdown"
description: "Two small features that depend on parsing your content, not guessing at it."
pubDate: 2025-02-11
tags: ["content", "tooling"]
---
Readers like to know how long a post takes and where its sections are. Both can be computed while the Markdown is parsed.

## Reading time

Count words in the rendered text, ignoring code fences, and divide by a typical adult reading speed of about 200 words per minute. Round up and never show less than one minute.

```js
function readingTime(text) {
  const words = text.trim().split(/\s+/).length;
  return Math.max(1, Math.ceil(words / 200));
}
```

## Table of contents

While parsing, collect each heading with its depth, text, and generated slug. A list of those records is enough to render a nested outline.

### Slug rules

Lowercase the text, replace runs of non alphanumeric characters with a hyphen, and trim hyphens from the ends. Add a numeric suffix when two headings produce the same slug.

## Where to compute

Do it once at build time and store the result with the entry. Recomputing in every request wastes work and risks the TOC drifting from the anchors in the HTML.
