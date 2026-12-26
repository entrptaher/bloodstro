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
  awk 'NR==1 && $0=="---" {print; print "layout: ../../layouts/Post.astro"; next} {print}' "$f" > "$out.tmp"
  cmp -s "$out.tmp" "$out" 2>/dev/null && rm "$out.tmp" || mv "$out.tmp" "$out"
done
