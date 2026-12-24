#!/bin/bash
# SSR variant of the demo, like bloodstro-demo/scripts/build.sh server (keeps .ssr/.bloodstro and dist between runs)
cd ~/.cache/bs-perf/site && scripts/sync-mdx.sh && mkdir -p .ssr && rsync -a --delete --exclude dist --exclude .bloodstro --exclude .ssr src public .ssr/ && rsync -a ondemand/pages/ .ssr/src/pages/ && rsync -a ondemand/src/ .ssr/src/
sed 's/output: \.Static/output: .Server/; s/CacheConfig { enabled: true/CacheConfig { enabled: false/' bloodstro.config.blood > .ssr/bloodstro.config.blood
find .ssr/src/pages -name '*.bstro' | while read -r f; do awk 'BEGIN{n=0} {print} $0=="---" && n==0 {n=1; print "export prerender = false"; next}' "$f" > "$f.tmp"; mv "$f.tmp" "$f"; done
