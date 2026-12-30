---
title: "Routes and pagination"
description: "Predict which file answers a URL and where the first page lives."
order: 2
---

## Trace a request

Look at [the route table](/routes). Try to predict the result before following each link.

| URL | Winning file under `src/pages` |
| --- | --- |
| [About](/routes/about) | `routes/about.bstro` |
| [Hello](/routes/hello) | `routes/[slug].bstro` |
| [Nested guide](/routes/docs/guide/setup) | `routes/docs/[...rest].bstro` |

The literal `docs` segment wins over the wider catch-all. Inside the selected template, `ctx.param("rest")` contains the remaining path. To generate another static example, add its parameter value to the route’s `get_static_paths()` return value and rebuild.

## Find page one

Compare [the first blog page](/blog) with [page two](/blog/page/2). The first has a dedicated index. The numbered route starts at two. It checks the number against the page count before computing a slice, and a request for `/blog/page/9` on the stock demo returns a 404.

For a single-template alternative, visit [the pagination example](/paginate). In `src/pages/paginate/[...page].bstro`, the rest parameter can be empty, so this one route serves the first page too.

## Change the page size

Change the example’s `size: 4` to `size: 3` in both the path generator and the rendering options. Rebuild, follow Next until it disappears and check the reported last page. If the two sizes differ, the links and generated files can disagree.
