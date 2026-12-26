# Minimal

The smallest Bloodstro project: one static page rendered from a layout and a component, styled with a
global stylesheet. The build writes plain HTML and CSS to `dist/`, with no JavaScript on the page.

## Commands

Run these from inside this directory, with `bloodstro` on `PATH`.

| Command | Action |
| :------ | :----- |
| `bloodstro dev` | Start the dev server with live reload |
| `bloodstro build` | Build the static site into `dist/` |
| `bloodstro preview` | Serve the built site locally |
| `bloodstro check` | Type-check pages and components without building |

## Project structure

```text
/
├── bloodstro.config.blood
├── public/
│   └── favicon.svg
└── src/
    ├── components/
    │   └── Greeting.bstro
    ├── layouts/
    │   └── Base.bstro
    ├── pages/
    │   └── index.bstro
    └── styles/
        └── global.css
```

## What this demonstrates

- [The frontmatter of a `.bstro` file](../../docs/guides/components.md#the-frontmatter): code between the
  `---` fences runs at build time, the markup below it is the template.
- [Props](../../docs/guides/components.md#props): `Greeting.bstro` takes a required `name` and a `role`
  with a default value.
- [Layouts and slots](../../docs/guides/layouts.md): `Base.bstro` holds the document head and renders the
  page into its `<slot />`.
- [Global styles](../../docs/guides/styles-and-scripts.md#global-styles): importing `global.css` from the
  layout styles every page.
- [Static output](../../docs/guides/rendering.md#static-output): `output: .Static` writes
  `dist/index.html` once, at build time.
