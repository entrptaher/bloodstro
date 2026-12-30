# Bloodstro design assets

Brand logos, showcase screenshots, design tokens, shared CSS components and open-licensed fonts.

The look: `#0a0a0a` ground, `#dc1f3a` brand red, lowercase monospace body copy, keywords in red stamps, uppercase letter-spaced headings, tabs with a red underline, benchmark bars with the labels outside the track, and the Bloodstro drop mark.

## Layout

| path | contents |
|---|---|
| `brand/` | `logo.svg` (drop mark and wordmark), `mark.svg` (drop mark alone), `favicon.svg` |
| `shots/` | Showcase screenshots as SVG: Bloodstro next to Astro at 1280 and 390 px (`home`, `post`, `search`), the animated `islands.svg` and `dev-loop.svg`, and `terminal.svg` (a first-run CLI transcript for the README that replays itself). Each animated shot also carries a still of one moment, which is what shows when the reader asks for reduced motion |
| `gen_terminal.py` | Draws `shots/terminal.svg` from a real first-run transcript and animates it; text is outlined with `svgkit.py` |
| `tokens.css` | Colour, spacing and font-stack custom properties (`--bs-*`); the seed file, tokens are never renamed |
| `components.css` | Shared component classes; imports `tokens.css` and `fonts/fonts.css` |
| `fonts/` | WOFF2 subsets, `fonts.css` (`@font-face` rules and the font-stack tokens) and the license texts |
| `site/global.src.css` | Source stylesheet of the two demo sites; `split_css.py` splits it into their per-feature stylesheets |
| `tools/` | `css_split.py`, `css_prune.py` and `CSS_PRUNE.md`: stylesheet splitting, and the reference implementation and notes for build-time unused-CSS removal |

## Tokens and components in a site

Keep `tokens.css`, `components.css` and `fonts/` in one directory (the `@import` paths in `components.css` are relative), link `components.css` and put `class="bs-page"` on `<body>`:

```html
<link rel="stylesheet" href="/design/components.css">
<body class="bs-page">
  <p>an <span class="bs-stamp">astro-style</span> framework for <span class="bs-stamp">blood</span>.</p>
  <h2 class="bs-h">really fast</h2>
  <div class="bs-tabs"><button class="bs-tab is-active">build</button><button class="bs-tab">ssr</button></div>
  <div class="bs-bar"><i style="--bs-v:.42"></i></div> <span class="bs-verdict">2.37× faster</span>
  <div class="bs-panel">$ bloodstro new mysite</div>
  <a class="bs-link bs-link--out" href="https://example.com">full results</a>
  <div class="bs-drips"></div>
</body>
```

- `bs-stamp`: keyword in a red box, once or twice per paragraph.
- `bs-h`, `bs-display`: heading and display text.
- `bs-tabs`, `bs-tab`: `is-active` or `aria-selected="true"` marks the active tab.
- `bs-bar`, `bs-verdict`: `--bs-v` is the fill fraction (0 to 1); `bs-bar--loss` and `bs-verdict--loss` style the slower side. Show losses in the same size as wins.
- `bs-panel`: box for commands.
- `bs-link`, `bs-link--out`: link, the second with an `↗`.
- `bs-lockup`: wordmark with the drop mark; it applies `filter: url(#bs-ink)`, so define that filter once in an inline `<svg>` on the page.
- `bs-drips`: pure CSS divider.

All motion stops under `prefers-reduced-motion`: the site CSS only animates inside `@media (prefers-reduced-motion: no-preference)`, and each animated shot in `shots/` falls back to its still frame.

To copy the design system into the CLI assets (starter templates and the dev error overlay), run from the repository root:

```bash
bash bloodstro/cli/scripts/sync-design.sh
```

## Fonts and licenses

Every font in `fonts/` is licensed under the SIL Open Font License 1.1, with the license text next to it. The same notices are listed in `THIRD-PARTY-NOTICES.md` at the repository root.

| font | CSS family | files | license |
|---|---|---|---|
| IBM Plex Mono 400/500/600, Latin subset, renamed as the Reserved Font Name "Plex" requires | `Bloodstro Mono` | `bsmono-400.woff2`, `bsmono-500.woff2`, `bsmono-600.woff2` | `fonts/OFL-IBMPlexMono.txt` |
| Anton 400, Latin subset | `Bloodstro Display` | `anton-400.woff2` | `fonts/OFL-Anton.txt` |
| Liberation Serif Italic, subset and renamed for the demo `/fonts` page | `Field Serif`, in the demo's `src/assets/fonts/` | license only: `fonts/OFL-LiberationSerif.txt` | `fonts/OFL-LiberationSerif.txt` |

## Tools

`svgkit.py` outlines text with the fonts in `fonts/`, so the generated SVGs render without web fonts; it needs `fonttools`. Run the generators from `design/`, the stylesheet tools from the repository root.

| command | what it does |
|---|---|
| `python3 gen_brand.py` | Regenerates `brand/logo.svg`, `brand/mark.svg` and `brand/favicon.svg`. |
| `python3 gen_shots.py` | Regenerates the six static shots in `shots/` (`home`, `post`, `search` at 1280 and 390 px). |
| `python3 gen_terminal.py` | Regenerates `shots/terminal.svg`: the first-run transcript and the replay that types it out. |
| `python3 gen_shots_animated.py` | Regenerates the animated `shots/islands.svg` and `shots/dev-loop.svg`, each with the still frame that replaces its animation under reduced motion. |
| `python3 design/gen_fonts.py` | Rebuilds the font subsets and their copies in both demo sites; needs `fonttools` and `brotli`. |
| `python3 design/split_css.py` | Splits `site/global.src.css` into the per-feature stylesheets of `bloodstro-demo/src/styles/` and `astro-compare/src/styles/`. |
| `python3 design/tools/css_split.py` | Runs `split_css.py`, then adds the per-page stylesheet imports to both sites. |
| `python3 design/tools/css_prune.py <dist>` | Reference implementation of unused-CSS removal; prints the brotli size per page before and after. |
| `python3 design/site/gen-bench.py` | Writes `src/data/bench.json` for both demo sites from `bench/results/*.json`. |

The drop mark and the overall look follow the Blood website, whose assets are MIT licensed; see `THIRD-PARTY-NOTICES.md`.
