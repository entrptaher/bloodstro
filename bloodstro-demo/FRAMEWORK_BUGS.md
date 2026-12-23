# Framework bugs and gaps found while building the demo

Each item: where, repro, expected. Found with `bloodstro` built from `/home/ubuntu/dev/bloodstro/cli/out/bloodstro` (0.1.0).

## 1. MDX expressions must be Blood: JS arrow closures are rejected (blocks an unchanged content file)
- File: `bloodstro/content/src/mdx.blood` + `bloodstro/cli/src/codegen.blood` (`gen_markup_code`).
- Repro: `src/content/blog/mixing-components-and-data.mdx` (copied unchanged from the Astro twin) contains
  `export const checklist = ["a", "b"]` and `{checklist.map((item) => <li>{item}</li>)}`.
  Copy it to `src/pages/blog/` and run `bloodstro build`:
  `markup is only supported as ... list.map { x => <li/> } inside {}; found: checklist.map((item) => <markup>)`.
- Expected: accept the JS-style closure `(x) => <markup>` (and `x => <markup>`) in markup expressions as an alias of `{ x => ... }`,
  so MDX written for Astro builds. Workaround in the demo: `scripts/sync-mdx.sh` rewrites that single line in the generated page copy.

## 2. Raw HTML block tags in MDX are escaped as text
- File: `bloodstro/cli/src/gen.blood` (`mdx_compile(..., MarkdownOptions.default())`, `allow_html` is false) and `content/src/mdx.blood`.
- Repro: same file as above has a lowercase HTML block
  ```
  <ul>
    {checklist.map ...}
  </ul>
  ```
  Output is `<p>&lt;ul&gt;</p><li>..</li><p>&lt;/ul&gt;</p>` instead of `<ul><li>..</li></ul>`.
- Expected: in MDX, lowercase HTML tags are JSX elements and pass through (the Astro twin renders `<ul><li>Write the content</li>...</ul>`).
  MDX should always run with `allow_html: true`.

## 3. `--output server|static` CLI flag does not exist
- File: `bloodstro/cli/src/main.blood`; `bench/README.md` example calls `bloodstro build --output server`.
- Repro: `bloodstro build --output server` ignores the flag; the mode is only read (by text search) from `bloodstro.config.blood`.
- Expected: a flag (or env `BLOODSTRO_OUTPUT`) overriding `output`. The demo works around it with `scripts/build.sh static|server`.

## 4. `output: .Server` still prerenders every page unless each page says `export prerender = false`
- File: `bloodstro/cli/src/gen.blood` (`pre = !cfg.server || true`).
- Repro: build with `output: .Server`; `dist/client` contains all pages and the server answers them from files, never rendering.
- Expected (Astro semantics): `output: 'server'` makes pages on-demand by default, `export prerender = true` opts in. The `|| true` looks like a leftover.
  Demo workaround: `scripts/build.sh server` builds a staged copy with `export prerender = false` inserted in every page.

## 5. Ergonomics: component props that borrow need manual `.clone()`
- Passing `p.data.tags` / `p.id` (fields of a closure parameter) as a component prop fails with `BorrowedWrite` / `moved_read_param`
  (`site.c.pages__index.render ... mutating or dropping a borrowed slot`). The user must write `tags={p.data.tags.clone()}`.
- Expected: codegen clones non-`Copy` prop expressions when building `Props { ... }` (Astro props need no ceremony).
