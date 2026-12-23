#!/usr/bin/env bash
# MDX posts are compiled by the .bstro compiler only when they live under src/pages, so each
# src/content/blog/*.mdx is copied (body unchanged) to src/pages/blog/<id>.mdx with one added
# frontmatter line that selects the post layout. Run before `bloodstro build`.
set -eu
cd "$(dirname "$0")/.."
mkdir -p src/pages/blog
for f in src/content/blog/*.mdx; do
  [ -e "$f" ] || continue
  out="src/pages/blog/$(basename "$f")"
  # MDX expressions are Blood in Bloodstro (see FRAMEWORK_BUGS.md #1): the one JS arrow-function
  # closure `{xs.map((x) => <li>{x}</li>)}` is rewritten to the Blood closure `{xs.map { x => <li>{x}</li> }}`.
  awk 'NR==1 && $0=="---" {print; print "layout: ../../layouts/Post.astro"; next} {print}' "$f" \
    | sed -E 's/\.map\(\(([a-z_]+)\) => (<.*>)\)\}/.map { \1 => \2 }}/' > "$out.tmp"
  cmp -s "$out.tmp" "$out" 2>/dev/null && rm "$out.tmp" || mv "$out.tmp" "$out"
done
