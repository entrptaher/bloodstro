# Conformance failures

3 failing of 26. Each entry: repro, expected, actual, suspected file.

## [static-paths] getStaticPaths props reach the page

- Astro behavior: docs.astro.build/en/reference/routing-reference/#getstaticpaths (props: {...})
- Repro: cd /tmp/bs-conformance/data-props && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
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
- Repro: cd /tmp/bs-conformance/data-utf8 && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: S:café
- Actual: `fixture did not build (data-utf8): prerender failed for /sp/café (400): route answered 400 while prerendering
prerender failed`
- Suspected: rt/src/prerender.blood (path encoding while prerendering)

## [static-paths] params: value with a space is built and served, param decoded

- Astro behavior: docs.astro.build/en/reference/routing-reference/#getstaticpaths (params are percent-encoded in the URL)
- Repro: cd /tmp/bs-conformance/data-space && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: S:hello world
- Actual: `fixture did not build (data-space): prerender failed for /sp/hello world (400): route answered 400 while prerendering
prerender failed`
- Suspected: rt/src/prerender.blood (path encoding while prerendering)
