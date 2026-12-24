#!/bin/bash
# #20 spike: a seed database built in release mode (server output), so release site builds can reuse framework objects
set -eu
export PATH=$HOME/.blood/bin:$PATH
HERE=/data/workspace/dev/bloodstro; BS=$HERE/cli/out/bloodstro; W=$HOME/.cache/bs-build/relseed
rm -rf $W; mkdir -p $W/xdg/blood $W/p/src/pages $W/p/src/content/posts
rsync -a --exclude '.*blood-tmp-*' $HOME/.cache/blood/pkgs $W/xdg/blood/
export BLOODSTRO_NO_SEED=1 BLOODSTRO_OWN_DB=1 XDG_CACHE_HOME=$W/xdg BLOODSTRO_HOME=$HERE
printf 'namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config { site: "https://seed.example", output: .%s, security_headers: true }\n}\n' "${OUT:-Server}" > $W/p/bloodstro.config.blood
cp $HERE/cli/scripts/seed/post.md $W/p/src/content/posts/a.md
cp $HERE/cli/scripts/seed/index.bstro $W/p/src/pages/index.bstro
cd $W/p && /usr/bin/time -f "seed build wall %e cpu %U+%S rss %M KB" env BLOODSTRO_STORE=$W/store "$BS" build > $W/build.log 2>&1 || { tail -20 $W/build.log; exit 1; }
tail -1 $W/build.log
ls -d $W/store/db/p* | grep -v -- -isl
