#!/usr/bin/env bash
# Builds the prebuilt framework state ("seed") for the installed toolchain and framework sources.
# `bloodstro build` copies it into a new project database instead of checking and compiling the framework again
# (cold demo build: see cli/BUILD_PERF.md). Contents:
#   site/        database after building a one-page site (rt, http, content, islands SSR checked and compiled)
#   site-extras/ the same with bloodstro.extras in the workspace
#   isl/         island database after building one island (wasm client runtime checked and compiled)
#   k2-std/      blood's derived std state (normally derived on the first run: about 9 s and 1.1 GB RSS)
#   lock-cache/  package.lock files by manifest digest
#   toolchain    `blood --version` line; a seed from another toolchain is ignored
# The seed projects are as small as possible on purpose: Blood keeps its incremental path when a project only
# adds files to what the database saw, and re-checks everything when a file it saw is missing.
# Output: $BLOODSTRO_SEED, else <framework>/cli/out/seed. Takes about 20 s. Rerun after a toolchain or framework change
# (an older seed still works, it only saves less).
set -eu
# The toolchain package.lock pins wins; ~/.blood/bin is the fallback, so another default Blood
# version cannot shadow it (the seed records the toolchain it was built with).
PINNED=$HOME/.blood/toolchains/v0.0.19
if [ -x "$PINNED/blood" ]; then
  export PATH=$PINNED:$PATH
else
  export PATH=$HOME/.blood/bin:$PATH
fi
HERE=$(cd "$(dirname "$0")/../.." && pwd)
FW=${BLOODSTRO_HOME:-$HERE}
BS=${BLOODSTRO:-$HERE/cli/out/bloodstro}
SEED=${BLOODSTRO_SEED:-$FW/cli/out/seed}
W="$SEED.work"
rm -rf "$W" "$SEED.new"
mkdir -p "$W/xdg/blood" "$SEED.new/lock-cache"
[ -d "$HOME/.cache/blood/pkgs" ] && rsync -a --exclude '.*blood-tmp-*' "$HOME/.cache/blood/pkgs" "$W/xdg/blood/"
export BLOODSTRO_NO_SEED=1 BLOODSTRO_OWN_DB=1 XDG_CACHE_HOME="$W/xdg" BLOODSTRO_HOME="$FW"

mkproj() { # dir extras(0|1) island(0|1)
  mkdir -p "$1/src/pages" "$1/src/content/posts"
  local extra=""
  [ "$2" = 1 ] && extra=", security_headers: true"
  printf 'namespace site.config\n\npub fn config() -> bloodstro.rt.Config {\n    bloodstro.rt.Config { site: "https://seed.example", output: .Static%s }\n}\n' "$extra" > "$1/bloodstro.config.blood"
  # one page (one generated file) that reaches the framework parts most sites use: a content collection with a
  # derived frontmatter type, markdown, sorting, RSS, sitemap, a JSON response, params, status, class:list, map
  cp "$HERE/cli/scripts/seed/post.md" "$1/src/content/posts/a.md"
  cp "$HERE/cli/scripts/seed/index.bstro" "$1/src/pages/index.bstro"
  if [ "$3" = 1 ]; then
    mkdir -p "$1/src/islands"
    cp "$HERE/cli/fixtures/site/src/islands/Counter.island.blood" "$HERE/cli/fixtures/site/src/islands/Counter.bstro" "$1/src/islands/"
  fi
}
build() { # name dir
  (cd "$2" && BLOODSTRO_STORE="$W/store-$1" nice -n 10 "$BS" build >"$W/$1.log" 2>&1) || { tail -30 "$W/$1.log"; echo "seed build $1 failed"; exit 1; }
}
one_db() { # store-dir suffix
  local d; d=$(ls -d "$1"/p*"$2" 2>/dev/null | grep -v -- '-isl$' | head -1)
  [ "$2" = -isl ] && d=$(ls -d "$1"/p*-isl | head -1)
  [ -n "$d" ] || { echo "no database in $1"; exit 1; }
  echo "$d"
}
mkproj "$W/plain" 0 0; build site "$W/plain"
mkproj "$W/extras" 1 0; build site-extras "$W/extras"
mkproj "$W/isl" 0 1; build isl "$W/isl"
cp -a "$(one_db "$W/store-site/db" '')" "$SEED.new/site"
cp -a "$(one_db "$W/store-site-extras/db" '')" "$SEED.new/site-extras"
cp -a "$(one_db "$W/store-isl/db" -isl)" "$SEED.new/isl"
for s in site site-extras isl; do cp -a "$W/store-$s/lock-cache/." "$SEED.new/lock-cache/"; done
cp -a "$W/xdg/blood/k2-std" "$SEED.new/k2-std"
blood --version | head -1 > "$SEED.new/toolchain"
rm -rf "$SEED"; mv "$SEED.new" "$SEED"; rm -rf "$W"
# per-user copy (hard links, no extra space) for framework checkouts without a seed of their own (build.blood seed_dir)
USEED=$HOME/.cache/bloodstro/seed
if [ "$SEED" != "$USEED" ] && [ -z "${NO_USER_SEED:-}" ]; then
  mkdir -p "$(dirname "$USEED")"; rm -rf "$USEED.new"
  cp -al "$SEED" "$USEED.new" 2>/dev/null || cp -a "$SEED" "$USEED.new"
  rm -rf "$USEED"; mv "$USEED.new" "$USEED"
fi
du -sh "$SEED"/* | sed "s#$SEED/##"
echo "seed ready: $SEED ($(cat "$SEED/toolchain"))"
