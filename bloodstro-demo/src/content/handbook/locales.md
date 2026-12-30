---
title: "English and French"
description: "Keep the reader on the same chapter when changing languages."
order: 5
---

## Follow a language switch

Start in [Where water ends](/atlas/water) and choose Français. The URL becomes [the French chapter](/fr/atlas/water). Switch back and compare the title, introduction and image descriptions. Both pages use the same photographs in the same order.

The default locale in `bloodstro.config.blood` is English. The French route adds `fr` to the front of the path. Each route calls `site.lib.earth.atlas_paths()`, which returns a path for the landing page and one per chapter.

## Generate locale URLs

The template in `src/components/Atlas.bstro` takes the language from `ctx.current_locale()`. Pass the same unprefixed chapter path to both helpers.

```blood
let link = ctx.locale_url("fr", "atlas/land")
let alternate = ctx.locale_absolute_url("fr", "atlas/land")
```

Use the relative link for navigation and the absolute URL for the alternate link in the document head. Each page declares its own canonical URL. Search engines and screen readers also receive a language from the root element.

## Check the fallback

In the server edition, visit `/fr/about`. The configured fallback redirects to the English About page. The [small bilingual example](/hello) prints the computed locale and URLs so you can check your configuration before adding another section.
