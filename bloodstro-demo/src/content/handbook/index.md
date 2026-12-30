---
title: "Demo handbook"
description: "Build, inspect and extend Field Notes one working page at a time."
order: 0
---

Start in the `bloodstro-demo` directory. Each chapter pairs a page you can open with the source that produces it and a small change you can test.

## Run the site

With Blood and the Bloodstro CLI installed, build the static edition and start the preview server.

```bash
scripts/build.sh static
bloodstro preview --port 4440
```

Open [the blog](/blog), choose a post and follow a tag. Those three screens all start with files in the same folder. [Publishing posts](/docs/handbook/posts) traces the path from one file to all three screens.

## Pick an experiment

- Compare [two ways to serve images](/docs/handbook/images) and inspect which file your browser chose.
- Switch languages mid-chapter in the [orbital atlas](/atlas), then [trace the locale URLs](/docs/handbook/locales).
- Add a story without a network connection in the [CMS guide](/docs/handbook/cms).
- Follow a query through [this search box](/docs/handbook/search).

## Find a reference

The handbook search covers these chapters and the [original documentation](/docs). Try `route priority` for the routing rules or `PUBLIC_EDITION` for the footer setting. Words can appear in any order in the same section.
