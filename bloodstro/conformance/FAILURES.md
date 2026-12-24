# Conformance failures

10 failing of 40. Each entry: repro, expected, actual, suspected file.

## [render] spread_props

- Astro behavior: docs.astro.build/en/basics/astro-syntax#spread-attributes (P0 'spread props')
- Repro: cd /tmp/bs-conformance/render-spread_props-spread_props && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <p id="x" data-a="1">x</p>
- Actual: `fixture did not build (render-spread_props-spread_props): src/pages/spread_props.bstro:4:4: error: spread or bare '{...}' attributes are not supported on '<p>'; pass each attribute by name
1 error(s)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] dynamic_tag

- Astro behavior: docs.astro.build/en/basics/astro-syntax#dynamic-tags (P0 'dynamic tag')
- Repro: cd /tmp/bs-conformance/render-dynamic_tag-dynamic_tag && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <h2 class="a">x</h2>
- Actual: `fixture did not build (render-dynamic_tag-dynamic_tag): src/pages/dynamic_tag.bstro:4:1: error: unknown component '<Tag>': import it in the frontmatter, e.g. 'import Tag from "../components/Tag.bstro"'
1 error(s)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] attr_shorthand

- Astro behavior: Astro: {name} shorthand attribute
- Repro: cd /tmp/bs-conformance/render-attr_shorthand-attr_shorthand && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <p id="z">x</p>
- Actual: `fixture did not build (render-attr_shorthand-attr_shorthand): src/pages/attr_shorthand.bstro:4:4: error: spread or bare '{...}' attributes are not supported on '<p>'; pass each attribute by name
1 error(s)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] is_raw

- Astro behavior: is:raw (P0 attributes row)
- Repro: cd /tmp/bs-conformance/render-is_raw-is_raw && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <div>{not an expr}</div>
- Actual: `fixture did not build (render-is_raw-is_raw): [load] rejected syntax_error: 'not' is '!': write '!an' (site/c/pages__is_raw.blood) at src/pages/is_raw.bstro:4:36
 --> src/pages/is_raw.bstro:4:36
  |
8 |     bloodstro.rt.emit(mut out, not an expr)
root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-errors to show all)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] style_object

- Astro behavior: Astro: style={{obj}} object form
- Repro: cd /tmp/bs-conformance/render-style_object-style_object && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: literal: <p style="color:red">x</p>
- Actual: `fixture did not build (render-style_object-style_object): [load] rejected syntax_error: expected a newline or ';' (site/c/pages__style_object.blood) at src/pages/style_object.bstro:4:51
 --> src/pages/style_object.bstro:4:51
  |
9 |     bloodstro.rt.attr_dyn(mut out, "style", {color: c})
root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-errors to show all)`
- Suspected: cli/src/parse.blood / codegen.blood (feature not implemented)

## [render] class_list_nested

- Astro behavior: clsx: nested arrays
- Repro: cd /tmp/bs-conformance/render-class_list_nested && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: same canonical HTML as Astro
- Actual: `fixture did not build (render-class_list_nested): [load] rejected syntax_error: expected a newline or ';' (site/c/pages__class_list_nested.blood) at src/pages/class_list_nested.bstro:4:29
  --> src/pages/class_list_nested.bstro:4:29
   |
11 |     __cl1.add(["b", ["c", {d: t}]])
root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-errors to show all)`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood

## [render] attr_false_omitted

- Astro behavior: docs: attribute values false/null/undefined are omitted
- Repro: fixture render-attr_false_omitted (/tmp/bs-conformance/render-attr_false_omitted), port 4622
- Expected: same canonical HTML as Astro
- Actual: `ours=<input> | astro=<input data-a="false">`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood

## [render] attr_data_true

- Astro behavior: Astro 7.5.3 renders data-*={true} as data-t="true"
- Repro: fixture render-attr_data_true (/tmp/bs-conformance/render-attr_data_true), port 4624
- Expected: same canonical HTML as Astro
- Actual: `ours=<p data-t="">x</p> | astro=<p data-t="true">x</p>`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood

## [render] fragment_set_html

- Astro behavior: Astro 7.5.3 output of the same template, built from /home/ubuntu/dev/astro-compare/node_modules
- Repro: cd /tmp/bs-conformance/render-fragment_set_html && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: same canonical HTML as Astro
- Actual: `fixture did not build (render-fragment_set_html): error: source was superseded by a newer owner (pid 372260, build)`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood

## [render] body_text_braces

- Astro behavior: Astro 7.5.3 output of the same template, built from /home/ubuntu/dev/astro-compare/node_modules
- Repro: cd /tmp/bs-conformance/render-body_text_braces && /home/ubuntu/dev/bloodstro/conformance/out/bloodstro build
- Expected: same canonical HTML as Astro
- Actual: `fixture did not build (render-body_text_braces): [check] rejected untyped_literal: the literal has no type from its slot: annotate the binding, field, or parameter with a type that fits every operand (site.c.pages__body_text_braces.render) at src/pages/body_text_braces.bstro:4:36 (expr 16)
  --> src/pages/body_text_braces.bstro:4:36
   |
11 |     bloodstro.rt.emit(mut out, a + 1)
error: 1 definition(s) refused`
- Suspected: cli/src/codegen.blood (template codegen), rt/src/render.blood
