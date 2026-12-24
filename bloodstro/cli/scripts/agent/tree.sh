#!/bin/sh
# Private framework tree for build-agent: committed HEAD plus build-agent's own uncommitted files, so other agents'
# work in progress cannot break these builds. Usage: tree.sh  (then use $TREE/bloodstro/...)
set -eu
R=/home/ubuntu/dev; TREE=$HOME/.cache/bs-build/tree
mkdir -p $TREE.new
git -C $R archive HEAD bloodstro workspace.blood package.lock 2>/dev/null | tar -x -C $TREE.new 2>/dev/null || git -C $R archive HEAD bloodstro | tar -x -C $TREE.new
cd $R
for f in $(git status --porcelain -- bloodstro/cli/src/main.blood bloodstro/cli/src/build.blood bloodstro/cli/src/project.blood bloodstro/cli/src/scaffold.blood bloodstro/cli/src/islands.blood bloodstro/cli/src/util.blood bloodstro/cli/src/post.blood bloodstro/cli/src/dev.blood bloodstro/cli/src/storegc.blood bloodstro/cli/src/lockfile.blood bloodstro/cli/src/dbwire.blood bloodstro/cli/src/tailwind.blood bloodstro/cli/src/fwbundle.blood bloodstro/cli/src/ssr.blood bloodstro/cli/src/sitemap.blood bloodstro/cli/assets bloodstro/cli/scripts bloodstro/cli/fixtures bloodstro/cli/BUILD_PERF.md bloodstro/conformance/areas | awk '{print $2}'); do
  if [ -d "$f" ]; then mkdir -p $TREE.new/$f; cp -a $f/. $TREE.new/$f/; else mkdir -p $TREE.new/$(dirname $f); cp -a $f $TREE.new/$f; fi
done
mkdir -p $TREE
rsync -a --delete --exclude out --exclude .bloodstro --exclude dist --checksum $TREE.new/ $TREE/
rm -rf $TREE.new
# built assets that git ignores (extras/scripts/build-assets.sh)
rsync -a $R/bloodstro/extras/assets/dist/ $TREE/bloodstro/extras/assets/dist/
