# Build-time unused-CSS removal (SCORE #9): reference for compiler-agent / build-agent

`design/tools/css_prune.py` is a working reference (Python) of the step; port it to Blood in the build's post-render phase.

## Result on the demo (2026-12-24, shared machine)

| | CSS per page, brotli, median / max (100 pages) |
|---|---|
| before the split (one global.css) | 9.2 / 10.7 KB |
| split by feature (ede1793, today) | 5.2 / 7.2 KB |
| split + this prune | **3.8 / 5.2 KB** |
| Astro twin (same split, no prune) | 5.7 / 8.8 KB (several files per page) |

Validation: `design/tools/prunecheck.sh` builds one snapshot, takes full-page screenshots of 30 pages at 1280 and 390 px
(reduced motion), prunes the dist in place and shoots again: **0.000% pixel difference on every page at both widths**.

## Algorithm (per HTML page)

1. Tokens the page can match:
   - every tag name, class, id and attribute name in the HTML;
   - every identifier-like word (`[A-Za-z_][\w-]*`) of the page's scripts: inline `<script>`, `<script src>`, `modulepreload`;
   - every printable string (>= 2 chars) of the island `.wasm` files the page references (Blood islands set classes such as
     `copy`, `on`, `aria-selected` from their data section; without this the CopyCode button loses its style);
   - always `html`, `body`, `:root`, `*`.
2. For each style rule, split the selector list (commas outside parentheses) and keep a selector when every
   `.class`, `#id`, `tag` and `[attribute]` it names is in the token set. Before that, drop the arguments of
   `:not() :is() :where() :has() :nth-*() :lang() :dir()` and all pseudo-classes/elements (`:hover`, `::before`, ...), so
   state rules survive. Pull attribute names out *before* stripping pseudo-classes (`[data-bs-cid-x]` contains `:`-free
   names, but `:data-...` would otherwise be eaten as a pseudo-class; that bug dropped every scoped style in the first try).
3. Drop the rule when no selector survives; rebuild it with the surviving selectors.
4. `@media`/`@supports`: recurse, drop when empty. `@keyframes NAME`: keep when a kept rule's declarations mention NAME.
   `@font-face`: keep when its family is mentioned by a kept rule or a custom property value (font stacks live in `--text`).
5. Everything else (`@import`, `@charset`, `@layer` statements) passes through.

Not a structural matcher on purpose: no combinator or `:nth-child` evaluation, so nothing that might apply is removed.

## Where the CSS goes

- simplest (what prunecheck tests): one pruned stylesheet per page (`/_pruned/<page>.css`); loses cross-page caching.
- better: group pages with the same token signature into shared files, or inline the pruned CSS into a `<style>` (one request
  less per page, SCORE #8; the CSP builder must hash it like the other inline blocks).
- client router: the head merge in `bs-router.js` already swaps stylesheets per page.

## Tests to port

- a selector whose class is only set by an island (`.copy`, `.panel.on`, `[aria-selected=true]`) stays;
- scoped styles `.x[data-bs-cid-…]` stay on their page and go on others;
- `:root[data-theme=light] …` stays (theme script mentions `data-theme`);
- `@keyframes` used only by a removed rule go; used by a kept rule stay;
- output equals input for a page that uses every rule.
