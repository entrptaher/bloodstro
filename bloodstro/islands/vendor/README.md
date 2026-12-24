Vendored third-party files (MIT), copied byte for byte from npm:
- `partytown/` is `lib/` of `@qwik.dev/partytown@1.0.6`; `partytown-snippet.js` is the static part of its `partytownSnippet()` output (everything after the config prelude).
- `alpine.min.js` is `dist/cdn.min.js` of `alpinejs@3.17.6`.
They are read at build time by integrations (islands/src/integration.blood `vendor_dir`).
