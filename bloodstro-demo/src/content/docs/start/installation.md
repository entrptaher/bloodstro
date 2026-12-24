---
title: "Installation"
description: "Build the demo as static files or as a server."
section: "Start here"
order: 2
---

The demo builds in two ways. Pick the one your host needs.

## Build commands

::::tabs
:::tab[Static]
```bash
scripts/build.sh static
bloodstro preview --port 4440
```
:::
:::tab[Server]
```bash
scripts/build.sh server
./dist/server --port 4440
```
:::
::::

## Check the result

Open the home page and compare it with the Astro twin of the same site.

:::caution
A static build refuses pages marked `export prerender = false`; those need the server build.
:::
