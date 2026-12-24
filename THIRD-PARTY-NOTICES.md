# Third-Party Notices

Bloodstro is built on the Blood language and its standard packages, and reuses code and ideas from the projects below. Each entry lists what is used, where, the upstream copyright and the license. GNU-licensed (GPL, LGPL, AGPL) code is never included.

## Blood (std and pkg/*) — MIT License
Bloodstro depends on Blood's standard library and packages (`std`, `pkg/http`, `pkg/tls`, `pkg/sql`, `pkg/bsqlite`, `pkg/pg`, `pkg/md`, `pkg/image`, `pkg/brotli`, ...).
- Copyright (c) 2026 Anomaly
- License: MIT; see https://github.com/anomalyco/blood/blob/main/LICENSE and Blood's own THIRD-PARTY-NOTICES.md for the works it incorporates.

<!-- reuse-scout and owners add entries below, one per adopted project, in the commit that adopts it -->

## Fonts (design-agent) — SIL Open Font License 1.1
Shipped in `bloodstro-demo/public/fonts`, `astro-compare/public/fonts`, `design/fonts` and the `/fonts` demo font in both `src/assets/fonts`. Full license texts: `design/fonts/OFL-*.txt`, `*/src/assets/fonts/OFL.txt`.
- IBM Plex Mono 400/500/600, Copyright 2017 IBM Corp., with Reserved Font Name "Plex". Latin subsets, renamed "Bloodstro Mono" in CSS and in the name tables (design/gen_fonts.py).
- Anton, Copyright 2020 The Anton Project Authors (https://github.com/googlefonts/AntonFont). Latin subset, no Reserved Font Name.
- Liberation Serif Italic 2.1.5, Digitized data copyright (c) 2010 Google Corporation with Reserved Font Arimo, Tinos and Cousine; Copyright (c) 2012 Red Hat, Inc. with Reserved Font Name Liberation. Basic Latin subset renamed "Field Serif" (design/gen_fonts.py); replaces a GNU FreeFont subset.

## Blood website look and drop mark (design-agent) — MIT License
The design system (`design/`, the demo sites' styles and icons) follows blood-lang.org: the drop mark is redrawn after `docs/assets/blood.svg` of the Blood repository, and the palette, stamps and ink-bleed filter follow its pages. Copyright (c) 2026 Anomaly, MIT License (https://github.com/anomalyco/blood/blob/main/LICENSE). No Blood website font is used (their Open Mono files carry no license).

