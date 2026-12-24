#!/bin/bash
export PATH=$HOME/.blood/bin:$PATH BLOODSTRO_STORE=$HOME/.cache/bs-perf/store XDG_CACHE_HOME=$HOME/.cache/bs-perf/xdg BLOODSTRO_HOME=$HOME/.cache/bs-perf/ws2
export ESBUILD=$(ls $HOME/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)
cd ~/.cache/bs-perf/site/.ssr && s=$(date +%s) && $BLOODSTRO_HOME/bloodstro build --compile 2>&1 | tail -12; echo "total $(( $(date +%s)-s )) s"; ls -l dist
