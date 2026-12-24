# Conformance failures

1 failing of 11. Each entry: repro, expected, actual, suspected file.

## [compiler_expr] attributes keep source order (class where it is written)

- Astro behavior: Astro writes attributes in source order
- Repro: see fixture
- Expected: same attribute order as Astro for h1, p and b
- Actual: `ours=[['id', 'title', 'class'], ['data-a', 'id', 'class'], ['title', 'class']] | astro=[['class', 'id', 'title'], ['data-a', 'class', 'id'], ['title', 'class']]`
- Suspected: cli/src/codegen.blood gen_attrs
