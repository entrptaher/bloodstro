---
title: "Components and styles"
description: "Use a slot for markup and a CSS variable for an instance-specific color."
order: 3
---

## Pass a value into a slot

Open [Slots](/slots). The page owns an array of names. The Ledger component owns the list and the counter. Each time it calls `slots.render("default", [it.clone(), "$n"])`, the page receives a name and a number.

In `src/pages/slots.bstro`, swap the positions of the bold number and the italic name. All rows should change together. Then edit the paragraph marked `slot="note"`. That paragraph appears once below the list because Ledger renders the named slot outside the loop.

## Color one instance

Each tile on [Styles](/styles) is a separate Swatch. Add a fourth call inside the grid in `src/pages/styles/index.bstro`.

```html
<Swatch color="#80cbc4" label="Sea glass" />
```

Look at `src/components/Swatch.bstro`. The style block maps the color prop to `--c` with `define:vars`. The chip and border both read `var(--c)`. Changing the new prop should affect only the fourth tile.

## Keep state between pages

Type a word in the [transitions scratchpad](/transitions), then open a title. Its destination has a matching `transition:persist="scratchpad"`. The router keeps the input during that navigation. Reload the destination directly to see what the server supplies on its own.
