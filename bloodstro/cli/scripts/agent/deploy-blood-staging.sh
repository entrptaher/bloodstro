#!/usr/bin/env bash
# Deploys a built Blood compiler binary into a private toolchain home (layout of ~/.blood) without touching
# ~/.blood, ~/.cache/blood or XDG_CACHE_HOME. Writes <dest>/env.sh to source before blood/bloodstro commands.
# Also keeps a bin/blood symlink beside the toolchain so BLOODSTRO_SEED's explicit seed works by default.
#
# usage: BIN=~/.cache/bs-build/blood-dev bash bloodstro/cli/scripts/agent/deploy-blood-staging.sh [dest-root]
#   dest-root default: ~/.cache/bs-build/blood-staging-tc
# Env:
#   BASE_TC   base toolchain dir to copy share/ from (default ~/.blood/toolchains/v0.0.19)
#   STD_STORE sealed std-store built by BIN itself (default ~/.cache/bs-build/blood-dev-std-store;
#             required because the K2 seal binds std-store bytes to the compiler image)
set -eu
BIN=${BIN:-$HOME/.cache/bs-build/blood-dev}
BASE_TC=${BASE_TC:-$HOME/.blood/toolchains/v0.0.19}
STD_STORE=${STD_STORE:-$HOME/.cache/bs-build/blood-dev-std-store}
D=${1:-$HOME/.cache/bs-build/blood-staging-tc}
H=$D/home
V=$(basename "$BASE_TC")

[ -x "$BIN" ] || { echo "BIN not executable: $BIN" >&2; exit 2; }
[ -s "$STD_STORE/sysroot.k2" ] || { echo "STD_STORE lacks sysroot.k2 (build it with blood-build.sh): $STD_STORE" >&2; exit 2; }
[ -d "$BASE_TC/share" ] || { echo "BASE_TC lacks share/: $BASE_TC" >&2; exit 2; }

mkdir -p "$H/.blood/toolchains/$V" "$H/.blood/bin" "$H/.cache/blood" "$H/.cache/bloodstro"
if [ ! -d "$H/.blood/toolchains/$V/share" ]; then
  cp -rL "$BASE_TC/share" "$H/.blood/toolchains/$V/"
fi
rm -rf "$H/.blood/toolchains/$V/std-store"
cp -r "$STD_STORE" "$H/.blood/toolchains/$V/std-store"
chmod -R u+rwX "$H/.blood/toolchains/$V/std-store"
cp -f "$BIN" "$H/.blood/toolchains/$V/blood"
chmod 755 "$H/.blood/toolchains/$V/blood"
ln -sfn "toolchains/$V" "$H/.blood/default"
ln -sfn ../default/blood "$H/.blood/bin/blood"
if [ -x "$H/.blood/toolchains/$V/blood-dev" ]; then
  ln -sfn ../default/blood-dev "$H/.blood/bin/blood-dev"
fi
if [ ! -d "$H/.cache/blood/pkgs" ]; then
  rsync -a --exclude '.*blood-tmp-*' "$HOME/.cache/blood/pkgs" "$H/.cache/blood/"
fi
ln -sfn "$HOME/.cache/bloodstro/seed" "$H/.cache/bloodstro/seed"
[ -e "$H/.npm" ] || ln -s "$HOME/.npm" "$H/.npm"
[ -e "$H/.local" ] || ln -s "$HOME/.local" "$H/.local"

cat > "$D/env.sh" <<EOF
# Private patched-Blood environment: source this before running blood or bloodstro.
# HOME is private (toolchain $V + private .cache/blood pkgs); seed points at the real seed via BLOODSTRO_SEED.
export REAL_HOME=$HOME
export HOME=$H
export BLOODSTRO_SEED=$HOME/.cache/bloodstro/seed
export BLOOD_STD_STORE=$H/.blood/toolchains/$V/std-store
export PATH=\$HOME/.blood/bin:\$(echo "\$PATH" | sed "s#\$REAL_HOME/.blood/bin:##g")
unset XDG_CACHE_HOME
EOF

echo "deployed $BIN -> $H/.blood/toolchains/$V/blood"
REAL_H=$HOME
HOME=$H PATH="$H/.blood/bin:$PATH" "$H/.blood/bin/blood" --version
echo "next: source $D/env.sh   # then run blood / bloodstro build in a bsrun slot"
