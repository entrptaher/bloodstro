#!/bin/bash
export PATH=$HOME/.blood/bin:$PATH BLOODSTRO_STORE=$HOME/.cache/bs-perf/store XDG_CACHE_HOME=$HOME/.cache/bs-perf/xdg BLOODSTRO_HOME=$HOME/.cache/bs-perf/fw
export ESBUILD=$(ls $HOME/.npm/_npx/*/node_modules/esbuild/bin/esbuild 2>/dev/null | head -1)
cd ~/.cache/bs-perf/site/.ssr && /home/ubuntu/dev/bloodstro/cli/out/bloodstro build ${BUILD_ARGS:-} 2>&1 | tail -${TAIL:-8}
