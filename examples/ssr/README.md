# Server output

A site built with `output: .Server`. The build writes a native binary to `dist/server` and the prerendered
pages and assets to `dist/client`; the binary renders the on-demand pages per request, with no JavaScript
runtime.

## Commands

Run these from inside this directory, with `bloodstro` on `PATH`.

| Command | Action |
| :------ | :----- |
| `bloodstro dev` | Start the dev server with live reload |
| `bloodstro build` | Build the server binary and the client files into `dist/` |
| `bloodstro preview` | Serve the built site locally |
| `bloodstro check` | Type-check pages, components and endpoints without building |

Run the built site on its own with `./dist/server --port 4321`.

## Project structure

```text
/
├── bloodstro.config.blood
├── public/
│   └── favicon.svg
└── src/
    ├── islands/
    │   ├── Counter.bstro
    │   └── Counter.island.blood
    ├── layouts/
    │   └── Base.bstro
    ├── pages/
    │   ├── api/
    │   │   └── greeting.json.blood
    │   ├── about.bstro
    │   └── index.bstro
    └── styles/
        └── global.css
```

## What this demonstrates

- [Server output](../../docs/guides/rendering.md#server-output): pages are rendered on demand unless they
  opt out, and the build writes `dist/server` plus `dist/client`.
- [Reading the request](../../docs/guides/components.md#the-ctx-object): `index.bstro` reads
  `ctx.query_param("name")` and answers `/` and `/?name=Bloodstro` differently.
- [Prerendering one page](../../docs/guides/rendering.md#server-output): `about.bstro` has
  `export prerender = true`, so it is built once and served as a file.
- [A JSON endpoint](../../docs/guides/endpoints.md#on-demand-endpoints): `api/greeting.json.blood` returns
  `http.Response.json(200, ...)` per request and answers `405` to the methods it does not define.
- [An island](../../docs/guides/islands.md#anatomy-of-an-island): `Counter` is a Blood type compiled to
  WebAssembly and started by `client:visible`; the page it sits on is still rendered by the server.

## Deploying

`dist/server` is the whole backend. Copy `dist/server` and `dist/client` to a host and start the binary;
see [Deployment](../../docs/guides/deployment.md#server-output-one-binary).
