#!/usr/bin/env bash
# Installs the bloodstro CLI together with the framework tree it reads at build time.
#
#   ./install.sh          install (prebuilt release when there is one, otherwise build from source)
#   ./install.sh doctor   report missing prerequisites and how to install them
#   ./install.sh build    build from this checkout
#
# The CLI reads the runtime, islands, content and extras sources from a framework tree, so the installer keeps a
# shallow checkout in ~/.bloodstro/src, puts the binary in <framework>/cli/out and writes a launcher into
# $BLOODSTRO_BIN_DIR (default ~/.blood/bin). A downloaded release binary is checked against the release SHA256SUMS.
# The Blood toolchain the package.lock pins is installed under ~/.blood/toolchains when it is missing, next to any
# other Blood version and without changing that version's default; the launcher puts it first on the CLI's PATH.
# Environment: BLOODSTRO_HOME (use your own framework tree, nothing is fetched), BLOODSTRO_BIN_DIR,
#              BLOODSTRO_FROM_SOURCE=1 (skip the prebuilt binary), BLOODSTRO_TMP (download staging directory),
#              BLOODSTRO_NO_PREFETCH=1 (skip the package prefetch that speeds up the first build)
set -eu

REPO=entrptaher/bloodstro
BLOOD_INSTALL_URL=https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
# The toolchain the committed package.lock pins (refs/tags/v0.0.19); a newer one rejects those ref pins.
BLOOD_VERSION=0.0.19
BLOOD_TOOLCHAIN=$HOME/.blood/toolchains/v$BLOOD_VERSION
BIN_DIR=${BLOODSTRO_BIN_DIR:-$HOME/.blood/bin}
SRC=$HOME/.bloodstro/src
ROOT=$(cd "$(dirname "$0")" && pwd)
# Stage downloads on disk next to the install: /tmp is often a small RAM disk that a toolchain archive
# does not fit in, and the Blood installer honours TMPDIR.
TMPDIR=${BLOODSTRO_TMP:-$HOME/.bloodstro/tmp}
mkdir -p "$TMPDIR"
export TMPDIR

say() { printf '%s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

install_blood() {
  if [ ! -x "$BLOOD_TOOLCHAIN/blood" ]; then
    if have blood; then
      say "Blood is on PATH, but Bloodstro needs $BLOOD_VERSION; installing that toolchain next to it..."
      blood_flags=--no-default
    else
      say "Installing the Blood toolchain..."
      blood_flags=
    fi
    btmp=$(mktemp -d)
    curl -fsSL --retry 3 "$BLOOD_INSTALL_URL" -o "$btmp/install.sh"
    # shellcheck disable=SC2086
    sh "$btmp/install.sh" --version "$BLOOD_VERSION" $blood_flags
    rm -rf "$btmp"
  fi
  [ -x "$BLOOD_TOOLCHAIN/blood" ] || { say "error: $BLOOD_TOOLCHAIN/blood is missing after installing the toolchain"; exit 1; }
  # Everything below (package prefetch, a build from source, the launcher) runs the pinned toolchain.
  PATH=$BLOOD_TOOLCHAIN:$PATH
  export PATH
}

# Sets $FW, the framework tree the CLI will read. $1 = "checkout" lets this directory's checkout win over a fetch.
resolve_fw() {
  if [ -n "${BLOODSTRO_HOME:-}" ]; then
    FW=$BLOODSTRO_HOME
  elif [ "${1:-}" = checkout ] && [ -f "$ROOT/bloodstro/cli/scripts/build.sh" ]; then
    FW=$ROOT/bloodstro
  else
    FW=$SRC/bloodstro
  fi
}

doctor() {
  missing=0
  for tool in clang wasm-ld; do
    if have "$tool"; then
      say "ok       $tool ($(command -v "$tool"))"
    else
      say "missing  $tool"
      missing=1
    fi
  done
  if [ -x "$BLOOD_TOOLCHAIN/blood" ]; then
    say "ok       blood ($BLOOD_TOOLCHAIN/blood)"
  else
    say "missing  the pinned Blood v$BLOOD_VERSION toolchain at $BLOOD_TOOLCHAIN (run ./install.sh to install it)"
    missing=1
  fi
  if have brotli; then
    say "ok       brotli (optional)"
  else
    say "optional brotli not found (only used for smaller .br files)"
  fi
  if [ -d "$FW/rt/src" ]; then
    say "ok       framework ($FW)"
  else
    say "missing  framework tree at $FW (run ./install.sh to fetch it)"
    missing=1
  fi
  if [ "$missing" -eq 1 ]; then
    say ""
    say "Blood:   curl -fsSL -o blood-install.sh $BLOOD_INSTALL_URL && sh blood-install.sh --version $BLOOD_VERSION"
    say "Clang:   install clang 16+ and lld from your package manager (for example: sudo apt-get install clang lld)"
    return 1
  fi
}

# Fresh shallow clone into $SRC, replacing an earlier install (never a tree with local changes).
fetch_tree() {
  have git || { say "error: git is required to fetch the framework tree"; return 1; }
  if [ -e "$SRC" ]; then
    if [ ! -d "$SRC/.git" ]; then
      say "error: $SRC exists and is not a bloodstro checkout; move it away and run again"
      return 1
    fi
    if [ -n "$(git -C "$SRC" status --porcelain)" ]; then
      say "error: $SRC has local changes; move it away and run again"
      return 1
    fi
  fi
  ctmp=$(mktemp -d)
  if [ -n "${1:-}" ]; then
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$1" "https://github.com/$REPO.git" "$ctmp/src" \
      || { rm -rf "$ctmp"; return 1; }
  else
    git clone --quiet --depth 1 "https://github.com/$REPO.git" "$ctmp/src" || { rm -rf "$ctmp"; return 1; }
  fi
  mkdir -p "$(dirname "$SRC")"
  rm -rf "$SRC"
  mv "$ctmp/src" "$SRC" || return 1
  rm -rf "$ctmp"
}

build_from_source() {
  if [ -z "${BLOODSTRO_HOME:-}" ] && [ ! -f "$ROOT/bloodstro/cli/scripts/build.sh" ]; then
    say "Fetching the framework sources into $SRC..."
    fetch_tree "" || exit 1
  fi
  resolve_fw checkout
  [ -f "$FW/cli/scripts/build.sh" ] || { say "error: no framework build script at $FW/cli/scripts/build.sh"; exit 1; }
  have rsync || { say "error: rsync is required to build from source"; exit 1; }
  say "Building bloodstro from source (a few minutes the first time)..."
  bash "$FW/cli/scripts/build.sh"
}

verify_checksum() {
  file=$1
  asset=$2
  sums=$(curl -fsSL "https://github.com/$REPO/releases/latest/download/SHA256SUMS" 2>/dev/null) || return 0
  want=$(printf '%s\n' "$sums" | awk -v a="$asset" '$2 == a || $2 == "*" a { print $1; exit }')
  [ -n "$want" ] || return 0
  if have sha256sum; then
    got=$(sha256sum "$file" | cut -d' ' -f1)
  elif have shasum; then
    got=$(shasum -a 256 "$file" | cut -d' ' -f1)
  else
    say "note: no sha256sum or shasum found; skipping checksum verification"
    return 0
  fi
  if [ "$want" != "$got" ]; then
    say "error: checksum mismatch for $asset"
    rm -f "$file"
    exit 1
  fi
}

# Tag of the newest release, from the redirect of /releases/latest.
release_tag() {
  url=$(curl -fsSL -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest" 2>/dev/null) || return 1
  case "$url" in
    */releases/tag/*) printf '%s\n' "${url##*/}" ;;
    *) return 1 ;;
  esac
}

install_prebuilt() {
  if [ "${BLOODSTRO_FROM_SOURCE:-0}" = "1" ]; then
    say "BLOODSTRO_FROM_SOURCE=1: skipping the prebuilt binary."
    return 1
  fi
  asset=""
  case "$(uname -s):$(uname -m)" in
    Linux:x86_64) asset=bloodstro-linux-x64 ;;
    Linux:aarch64|Linux:arm64) asset=bloodstro-linux-arm64 ;;
    Darwin:arm64) asset=bloodstro-macos-arm64 ;;
    *) say "No prebuilt binary for $(uname -s) $(uname -m); building from source."; return 1 ;;
  esac
  ptmp=$(mktemp -d)
  if ! curl -fsSL "https://github.com/$REPO/releases/latest/download/$asset" -o "$ptmp/$asset"; then
    rm -rf "$ptmp"
    say "No prebuilt release binary could be downloaded; building from source."
    return 1
  fi
  verify_checksum "$ptmp/$asset" "$asset"
  if [ -z "${BLOODSTRO_HOME:-}" ]; then
    # the framework tree has to be the one the binary was built from
    tag=$(release_tag) || { rm -rf "$ptmp"; say "error: could not resolve the release tag of the newest release"; exit 1; }
    say "Fetching the framework tree of $tag..."
    fetch_tree "$tag" || { rm -rf "$ptmp"; exit 1; }
  fi
  resolve_fw ""
  mkdir -p "$FW/cli/out" || { rm -rf "$ptmp"; return 1; }
  chmod +x "$ptmp/$asset"
  mv "$ptmp/$asset" "$FW/cli/out/bloodstro" || { rm -rf "$ptmp"; return 1; }
  rm -rf "$ptmp"
}

write_launcher() {
  mkdir -p "$BIN_DIR"
  # The CLI runs the Blood compiler, so the launcher has to put the pinned toolchain on PATH itself: a user who
  # never exported it should still be able to run bloodstro, and another Blood version must not win.
  blood_bin=$BLOOD_TOOLCHAIN
  [ -x "$blood_bin/blood" ] || blood_bin=$(dirname "$(command -v blood || echo "$HOME/.blood/bin/blood")")
  cat > "$BIN_DIR/bloodstro.new" <<EOF
#!/bin/sh
# bloodstro launcher written by install.sh: points the CLI at its framework tree and Blood toolchain.
BLOODSTRO_HOME=\${BLOODSTRO_HOME:-$FW}
export BLOODSTRO_HOME
PATH=$blood_bin:\$PATH
export PATH
exec "$FW/cli/out/bloodstro" "\$@"
EOF
  chmod +x "$BIN_DIR/bloodstro.new"
  mv "$BIN_DIR/bloodstro.new" "$BIN_DIR/bloodstro"
}

# The first build of a machine downloads the framework's packages; doing it here keeps that wait inside
# the install instead of the user's first `bloodstro build` (measured: 16 s -> 9 s).
prefetch_packages() {
  if [ "${BLOODSTRO_NO_PREFETCH:-0}" = "1" ] || ! have blood; then
    return 0
  fi
  say "Fetching the compiler's packages so the first build is quick..."
  (cd "$FW" && blood pkg fetch) || say "note: package prefetch failed; the first build will fetch them itself"
}

# The install itself needs neither, so a missing linker only shows up as a confusing compile error later.
warn_missing_linkers() {
  missing=""
  for tool in clang wasm-ld; do
    have "$tool" || missing="$missing $tool"
  done
  if [ -n "$missing" ]; then
    say ""
    say "Heads up:$missing not found. Builds that link native code or islands need them:"
    say "  sudo apt-get install clang lld    # Debian and Ubuntu"
    say "  brew install llvm lld             # macOS"
  fi
}

case "${1:-}" in
  doctor) resolve_fw checkout; doctor; exit $? ;;
  build) install_blood; build_from_source; prefetch_packages; write_launcher; warn_missing_linkers ;;
  "")
    install_blood
    if ! install_prebuilt; then
      build_from_source
    fi
    prefetch_packages
    write_launcher
    warn_missing_linkers
    ;;
  *) say "usage: ./install.sh [doctor|build]"; exit 2 ;;
esac

say ""
say "Installed $BIN_DIR/bloodstro (framework tree: $FW)"
say "Add it to your PATH:  export PATH=\"$BIN_DIR:\$PATH\""
say ""
say "  bloodstro new my-site && cd my-site && bloodstro dev"
