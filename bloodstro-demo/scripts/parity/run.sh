#!/usr/bin/env bash
# usage: run.sh   sync + build demo and astro twin into ~/.cache/bs-demo (under the build lock)
export PATH=$HOME/.blood/bin:$PATH BLOOD_JOBS=2 ESBUILD=/home/ubuntu/.npm/_npx/d487fa8369b05107/node_modules/esbuild/bin/esbuild
cd ~/.cache/bs-demo
rsync -a --delete --exclude dist --exclude .bloodstro --exclude .ssr --exclude ondemand /home/ubuntu/dev/bloodstro-demo/ demo/
rsync -a --delete --exclude 'dist*' --exclude node_modules /home/ubuntu/dev/astro-compare/ astro/ --exclude node_modules
[ -e astro/node_modules ] || ln -s /home/ubuntu/dev/astro-compare/node_modules astro/node_modules
(cd demo && /home/ubuntu/dev/_work/bin/bsrun $HOME/.cache/bs-demo/fw/cli/out/bloodstro build 2>&1 | grep -E "complete|rror|warn")
(cd astro && /home/ubuntu/dev/_work/bin/bsrun npx astro build 2>&1 | grep -E "Complete!|rror")
