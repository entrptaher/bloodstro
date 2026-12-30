---
title: "Search with Wasm"
description: "Trace a query from a Markdown heading to a link in the results list."
order: 7
---

## Inspect the search index

Open [the handbook index](/docs/handbook/search.json) and search the response for `Read the srcset`. Its record has a title, a URL with a fragment and the text of that section. Follow [the fragment](/docs/handbook/images#read-the-srcset) and compare it with the heading ID.

The endpoint reads two collections at build time. The [six original docs pages](/docs) keep their own [compact heading index](/docs/search.json). Their text is also available in the handbook search. Add a second-level heading and a distinctive sentence to a handbook file, then rebuild. Both should appear in the expanded index.

## Match several words

Type `SRCSET read` in the handbook search. The Blood island splits the query into words, ignores ASCII case and requires every word in the same section. Title matches come first. The list shows up to ten links, and the status line announces the total.

Try a made-up word, then clear the field. The first action gives a no-results message. The second removes the results without changing the table of contents.

## Test without scripts

The template in `src/islands/HandbookSearch.bstro` initially hides the search control. The WebAssembly island reveals it when mounted. Disable scripts and reload. You can still follow every chapter in the sidebar and use the Previous and Next links.
