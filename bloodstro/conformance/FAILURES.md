# Conformance failures

42 failing of 449. Each entry: repro, expected, actual, suspected file.

## [static-paths] getStaticPaths props reach the page

- Astro behavior: docs.astro.build/en/reference/routing-reference/#getstaticpaths (props: {...})
- Repro: cd /home/ubuntu/.cache/bs-conformance/data-props && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: T:Alpha at /pr/a
- Actual: `fixture did not build (data-props): r___Lslug_R.render) at src/pages/pr/[slug].bstro:10:17 (expr 5)
  --> src/pages/pr/[slug].bstro:10:17
   |
13 |     let title = ctx.prop("title")
[check] rejected dot_call: no method '.with_prop' on 'bloodstro.rt.StaticPath' (site.c.pages__pr___Lslug_R.get_static_paths) at src/pages/pr/[slug].bstro:5:44 (expr 2)
 --> src/pages/pr/[slug].bstro:5:44
  |
5 |     let v: Vec<bloodstro.rt.StaticPath> = [bloodstro.rt.StaticPath.of("slug", "a").with_prop("title", "Alp`
- Suspected: rt/src/ctx.blood: StaticPath has only params; no props channel

## [static-paths] params: non-ASCII value is built and served, param decoded

- Astro behavior: docs.astro.build/en/reference/routing-reference/#getstaticpaths (params are percent-encoded in the URL)
- Repro: cd /home/ubuntu/.cache/bs-conformance/data-utf8 && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: S:café
- Actual: `fixture did not build (data-utf8): prerender failed for /sp/café (400): route answered 400 while prerendering
prerender failed`
- Suspected: rt/src/prerender.blood (path encoding while prerendering)

## [static-paths] params: value with a space is built and served, param decoded

- Astro behavior: docs.astro.build/en/reference/routing-reference/#getstaticpaths (params are percent-encoded in the URL)
- Repro: cd /home/ubuntu/.cache/bs-conformance/data-space && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: S:hello world
- Actual: `fixture did not build (data-space): prerender failed for /sp/hello world (400): route answered 400 while prerendering
prerender failed`
- Suspected: rt/src/prerender.blood (path encoding while prerendering)

## [markdown] md: braces_literal

- Astro behavior: Astro .md does not evaluate {braces} (only MDX does)
- Repro: cd /home/ubuntu/.cache/bs-conformance/markdown-braces_literal && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: same canonical HTML as Astro
- Actual: `fixture did not build (markdown-braces_literal): [load] rejected unbound_name: x is not bound; did you mean std.f32.E or std.f64.E? (site/c/pages__braces_literal.blood) at src/pages/braces_literal.md:4:32
 --> src/pages/braces_literal.md:4:32
  |
9 |     bloodstro.rt.emit(mut out, x)`
- Suspected: content/src (markdown renderer), cli/src (md page wiring)

## [markdown] md: entities

- Astro behavior: Astro 7.5.3 markdown output for the same .md (remark+GFM+smartypants defaults, docs.astro.build/en/guides/markdown-content/)
- Repro: fixture markdown (/home/ubuntu/.cache/bs-conformance/markdown), port 4447
- Expected: same canonical HTML as Astro
- Actual: `ours=<p>© & < < > “ ‘</p><p>&amp;</p> | astro=<p>© & < < > “ ’</p><p>&amp;</p>`
- Suspected: content/src (markdown renderer), cli/src (md page wiring)

## [markdown] md: script_passthrough

- Astro behavior: Astro 7.5.3 markdown output for the same .md (remark+GFM+smartypants defaults, docs.astro.build/en/guides/markdown-content/)
- Repro: fixture markdown (/home/ubuntu/.cache/bs-conformance/markdown), port 4447
- Expected: same canonical HTML as Astro
- Actual: `ours=<script>var a = 1<2;</script> | astro=<script>var a = 1 < 2;</script>`
- Suspected: content/src (markdown renderer), cli/src (md page wiring)

## [markdown] md: hr_break

- Astro behavior: Astro 7.5.3 markdown output for the same .md (remark+GFM+smartypants defaults, docs.astro.build/en/guides/markdown-content/)
- Repro: fixture markdown (/home/ubuntu/.cache/bs-conformance/markdown), port 4447
- Expected: same canonical HTML as Astro
- Actual: `ours=<p>a b<br>c</p><hr><hr> | astro=<p>a<br>b<br>c</p><hr><hr>`
- Suspected: content/src (markdown renderer), cli/src (md page wiring)

## [markdown] md: html_comment

- Astro behavior: Astro 7.5.3 markdown output for the same .md (remark+GFM+smartypants defaults, docs.astro.build/en/guides/markdown-content/)
- Repro: fixture markdown (/home/ubuntu/.cache/bs-conformance/markdown), port 4447
- Expected: same canonical HTML as Astro
- Actual: `ours=<p>para</p> | astro=<!--c--><p>para</p>`
- Suspected: content/src (markdown renderer), cli/src (md page wiring)

## [mdx] mdx: {/* comment */} renders nothing

- Astro behavior: docs.astro.build/en/guides/integrations-guide/mdx/
- Repro: cd /home/ubuntu/.cache/bs-conformance/mdx-mdx_comment && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: paragraphs a and b, no comment
- Actual: `fixture did not build (mdx-mdx_comment): [load] rejected syntax_error: Blood has no '/*' block comments; write each line as a '//' comment (site/c/pages__mdx_comment.blood) at src/pages/mdx_comment.mdx:6:32
 --> src/pages/mdx_comment.mdx:6:32
  |
9 |     bloodstro.rt.emit(mut out, /* c */)
root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-errors to show all)`
- Suspected: content/src (mdx_to_bstro), cli/src

## [render] spread_props

- Astro behavior: docs.astro.build/en/basics/astro-syntax#spread-attributes (P0 'spread props')
- Repro: cd /home/ubuntu/.cache/bs-conformance/render-spread_props-spread_props && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <p id="x" data-a="1">x</p>
- Actual: `fixture did not build (render-spread_props-spread_props): src/pages/spread_props.bstro:4:4: error: spread or bare '{...}' attributes are not supported on '<p>'; pass each attribute by name
1 error(s)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] dynamic_tag

- Astro behavior: docs.astro.build/en/basics/astro-syntax#dynamic-tags (P0 'dynamic tag')
- Repro: cd /home/ubuntu/.cache/bs-conformance/render-dynamic_tag-dynamic_tag && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <h2 class="a">x</h2>
- Actual: `fixture did not build (render-dynamic_tag-dynamic_tag): src/pages/dynamic_tag.bstro:4:1: error: unknown component '<Tag>': import it in the frontmatter, e.g. 'import Tag from "../components/Tag.bstro"'
1 error(s)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] attr_shorthand

- Astro behavior: Astro: {name} shorthand attribute
- Repro: cd /home/ubuntu/.cache/bs-conformance/render-attr_shorthand-attr_shorthand && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <p id="z">x</p>
- Actual: `fixture did not build (render-attr_shorthand-attr_shorthand): src/pages/attr_shorthand.bstro:4:4: error: spread or bare '{...}' attributes are not supported on '<p>'; pass each attribute by name
1 error(s)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] style_object

- Astro behavior: Astro: style={{obj}} object form
- Repro: cd /home/ubuntu/.cache/bs-conformance/render-style_object-style_object && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <p style="color:red">x</p>
- Actual: `fixture did not build (render-style_object-style_object): [load] rejected syntax_error: expected a newline or ';' (site/c/pages__style_object.blood) at src/pages/style_object.bstro:4:51
 --> src/pages/style_object.bstro:4:51
  |
9 |     bloodstro.rt.attr_dyn(mut out, "style", {color: c})
root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-errors to show all)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] is_raw

- Astro behavior: is:raw (P0 attributes row)
- Repro: cd /home/ubuntu/.cache/bs-conformance/render-is_raw-is_raw && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <div>{not an expr}</div>
- Actual: `fixture did not build (render-is_raw-is_raw): [load] rejected syntax_error: 'not' is '!': write '!an' (site/c/pages__is_raw.blood) at src/pages/is_raw.bstro:4:36
 --> src/pages/is_raw.bstro:4:36
  |
8 |     bloodstro.rt.emit(mut out, not an expr)
root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-errors to show all)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [styles] define:vars with an inline numeric literal

- Astro behavior: docs.astro.build/en/reference/directives-reference/#definevars
- Repro: cd /home/ubuntu/.cache/bs-conformance/styles-lit_vars && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: const n = 5
- Actual: `fixture did not build (styles-lit_vars): [check] rejected untyped_literal: the literal has no type from its slot: annotate the binding ('let n: u64 = 0'), suffix it ('1u64'), or type the field or parameter it fills (site.c.pages__lit_vars.render) at src/pages/lit_vars.bstro:5:20 (expr 16)
  --> src/pages/lit_vars.bstro:5:20
   |
11 |     __jv1.put("n", 5)
error: 1 definition(s) refused`
- Suspected: cli/src/codegen.blood (untyped integer literal in emitted code)

## [styles] {1 + 1} literal expression

- Astro behavior: docs.astro.build/en/reference/directives-reference/#definevars
- Repro: cd /home/ubuntu/.cache/bs-conformance/styles-lit_expr && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: <p>2</p>
- Actual: `fixture did not build (styles-lit_expr): [check] rejected untyped_literal: the literal has no type from its slot: annotate the binding ('let n: u64 = 0'), suffix it ('1u64'), or type the field or parameter it fills (site.c.pages__lit_expr.render) at src/pages/lit_expr.bstro:5:32 (expr 13)
  --> src/pages/lit_expr.bstro:5:32
   |
10 |     bloodstro.rt.emit(mut out, 1 + 1)
error: 1 definition(s) refused`
- Suspected: cli/src/codegen.blood (untyped integer literal in emitted code)

## [render] class_list_nested

- Astro behavior: clsx: nested arrays
- Repro: cd /home/ubuntu/.cache/bs-conformance/render-class_list_nested && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: same canonical HTML as Astro
- Actual: `fixture did not build (render-class_list_nested): [load] rejected syntax_error: expected a newline or ';' (site/c/pages__class_list_nested.blood) at src/pages/class_list_nested.bstro:4:29
  --> src/pages/class_list_nested.bstro:4:29
   |
11 |     __cl1.add(["b", ["c", {d: t}]])
root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-errors to show all)`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood

## [render] attr_false_omitted

- Astro behavior: docs: attribute values false/null/undefined are omitted
- Repro: fixture render-attr_false_omitted (/home/ubuntu/.cache/bs-conformance/render-attr_false_omitted), port 4453
- Expected: same canonical HTML as Astro
- Actual: `ours=<input> | astro=<input data-a="false">`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood

## [render] attr_data_true

- Astro behavior: Astro 7.5.3 renders data-*={true} as data-t="true"
- Repro: fixture render-attr_data_true (/home/ubuntu/.cache/bs-conformance/render-attr_data_true), port 4455
- Expected: same canonical HTML as Astro
- Actual: `ours=<p data-t="">x</p> | astro=<p data-t="true">x</p>`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood

## [http] q-values: gzip;q=1, br;q=0.5 prefers gzip

- Astro behavior: RFC 9110 section 12.5.3 (Accept-Encoding) and 8.8.3: distinct representations need distinct validators (q-values rank the codings)
- Repro: fixture transport (/home/ubuntu/.cache/bs-conformance/transport), port 4451
- Expected: gzip
- Actual: `Accept-Encoding 'gzip;q=1.0, br;q=0.5' -> Content-Encoding 'br' (status 200)`
- Suspected: rt/src/assets.blood (store.respond), rt/src/server.blood

## [http] Accept-Encoding: * served compressed

- Astro behavior: RFC 9110 section 12.5.3 (Accept-Encoding) and 8.8.3: distinct representations need distinct validators
- Repro: fixture transport (/home/ubuntu/.cache/bs-conformance/transport), port 4451
- Expected: br or gzip
- Actual: ``
- Suspected: rt/src/assets.blood (store.respond), rt/src/server.blood

## [http] OPTIONS on static page: Allow header with GET and HEAD

- Astro behavior: RFC 9110 section 9.3.7
- Repro: fixture transport (/home/ubuntu/.cache/bs-conformance/transport), port 4451
- Expected: Allow: GET, HEAD, OPTIONS
- Actual: `status 405 allow 'GET, HEAD'`
- Suspected: rt/src/assets.blood (store.respond), rt/src/server.blood

## [styles] :global(.inner) inside a scoped selector

- Astro behavior: docs.astro.build/en/guides/styles/#global-styles (:global())
- Repro: fixture styles (/home/ubuntu/.cache/bs-conformance/styles), port 4448
- Expected: .w:where(.bs-x) .inner{color:gold}
- Actual: `scope 'bs-8cc213ef' css=.w.inner{color:gold}body{margin:3px}.w:where(.bs-8cc213ef)>em{x:1}
`
- Suspected: cli/src/css.blood, cli/src/gen.blood, cli/src/codegen.blood

## [styles] define:vars on <script>: inline script with const n = 5, s = "a"

- Astro behavior: docs.astro.build/en/reference/directives-reference/#definevars (implies is:inline)
- Repro: fixture styles (/home/ubuntu/.cache/bs-conformance/styles), port 4448
- Expected: inline <script> with n and s bound, user code kept
- Actual: `<script>const n = {"n":5};const s = {"s":"a"};console.log(n, s)</script>`
- Suspected: cli/src/css.blood, cli/src/gen.blood, cli/src/codegen.blood

## [build-format] build.format=file writes dist/about.html

- Astro behavior: docs.astro.build/en/reference/configuration-reference/#buildformat
- Repro: cd /home/ubuntu/.cache/bs-conformance/format-file && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: dist/about.html exists, dist/about/index.html absent
- Actual: `fixture did not build (format-file): [check] rejected extra_struct_field: build_format (site.config.config) at bloodstro.config.blood:7:23 (expr 1)
 --> bloodstro.config.blood:7:23
  |
7 |         build_format: .File
error: 1 definition(s) refused`
- Suspected: rt/src/config.blood + cli/src/project.blood (no build.format option exists)

## [build-format] build.format=directory writes dist/about/index.html

- Astro behavior: docs.astro.build/en/reference/configuration-reference/#buildformat
- Repro: cd /home/ubuntu/.cache/bs-conformance/format-directory && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: dist/about/index.html exists, dist/about.html absent
- Actual: `fixture did not build (format-directory): [check] rejected extra_struct_field: build_format (site.config.config) at bloodstro.config.blood:7:23 (expr 1)
 --> bloodstro.config.blood:7:23
  |
7 |         build_format: .Directory
error: 1 definition(s) refused`
- Suspected: rt/src/config.blood + cli/src/project.blood (no build.format option exists)

## [redirects] redirect default status is 301 + Location

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects: default 301
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 301 /new
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect status 302

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 302
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect status 307

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 307
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect status 308

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 308
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect status 303

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects (303 is an allowed status)
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 303
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] dynamic redirect [slug]

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects: /blog/[slug] -> /posts/[slug]
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 301 /posts/hello
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] dynamic redirect rest + status

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 302 /d/a/b/c
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect to absolute URL

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects: external destination
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 301 https://example.com/x?y=1
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect target page is reachable

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 200 POST:hello
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect on HEAD

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 301 + Location
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect with POST uses 308

- Astro behavior: Astro redirects non-GET requests with 308 (core/redirects: method GET ? 301 : 308)
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 308 /new
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect with trailing slash /old/

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 301 /new (slash ignored)
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [redirects] redirect body has no page content

- Astro behavior: docs.astro.build/en/guides/routing/#configured-redirects
- Repro: cd /home/ubuntu/.cache/bs-conformance/redirects && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: body without NEW page
- Actual: `fixture did not build (redirects): error: the compiler store could not be read`
- Suspected: rt/src/router.blood (redirect rules), rt/src/server.blood

## [rewrite] middleware rewrite serves target content, URL unchanged (200)

- Astro behavior: docs.astro.build/en/guides/routing/#rewrites: rewrite serves another route without changing the URL
- Repro: cd /home/ubuntu/.cache/bs-conformance/rewrite && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: 200 TARGET at /mw-rewrite
- Actual: `fixture did not build (rewrite): [check] rejected dot_call: no method '.rewrite' on 'bloodstro.rt.Ctx' (site.middleware.before) at src/middleware.blood:4:49 (expr 8)
 --> src/middleware.blood:4:49
  |
4 |     if ctx.path == "/mw-rewrite" { return .Some(ctx.rewrite("/target")) }
error: 1 definition(s) refused`
- Suspected: rt (no ctx.rewrite API; see rt/src/ctx.blood)

## [dev] dev: compile error is reported in the response, server stays up

- Astro behavior: docs.astro.build/en/reference/cli-reference/#astro-dev (dev server refreshes the page when sources change) (error overlay)
- Repro: fixture dev (/home/ubuntu/.cache/bs-conformance/dev), port 4444
- Expected: error shown, server alive
- Actual: `after a compile error the browser still gets: status 200 body '<!DOCTYPE html><html><head><title>t</title></head><body><p id="v">V2</p></body></html>' (poll result None)`
- Suspected: cli/src/main.blood (dev loop), rt/src/server.blood (dev_events_response)

## [dev] dev: the error response names the file

- Astro behavior: docs.astro.build/en/reference/cli-reference/#astro-dev (dev server refreshes the page when sources change)
- Repro: fixture dev (/home/ubuntu/.cache/bs-conformance/dev), port 4444
- Expected: index.bstro in the error text
- Actual: `(200, '<!DOCTYPE html><html><head><title>t</title><script>(function(){var id=null,es=new EventSource(\'/_bs/dev\');es.addEventListener(\'build\',function(e){if(id===null){id=e.data}else if(id!==e.data){location.reload()}});es.onerror=function(){};})();</script></head><body><p id="v">V2</p></body></html>')`
- Suspected: cli/src/main.blood (dev loop), rt/src/server.blood (dev_events_response)
