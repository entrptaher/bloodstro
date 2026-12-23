# bloodstro.rt

Runtime used by generated code and by the site binary (`--prerender`, `--dev`, `--static`, `--port`, `--client`).

- `Ctx`: `param`, `query_param`, `header`, `cookie`, `body_text`, `body_json<T>`, `set_status`, `add_header`, `redirect`, `set_local`/`local`, `url`, `absolute_url`, `path`.
- `Config` (`bloodstro.config.blood`, `pub fn config()`): `site`, `base`, `output` (`.Static|.Server`), `trailing_slash`, `redirects`, `port`, `host`.
- Dynamic routes: `pub fn get_static_paths() -> Vec<bloodstro.rt.StaticPath>` in the page frontmatter; `StaticPath.of("slug","x").with("lang","en")`.
- Pagination: `paginate(total, size, current, base_url) -> Page {current,last,start,end,prev_url,next_url}`, `paginate_paths_from(total, size, first)` for a `[page]` route (pair with an index page for page 1).
- Endpoints: `src/pages/**/name.ext.blood`; middleware: `src/middleware.blood`.
- Static serving: ETag/304, HEAD, `Cache-Control: immutable` on `/_bs/*`, `.br`/`.gz` negotiation, `application/wasm`.
- Dev: `/_bs/dev` SSE stream carries the build id; the page reloads when it changes.
