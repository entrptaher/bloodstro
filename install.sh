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
# Environment: BLOODSTRO_HOME (use your own framework tree; the CLI is then built from it), BLOODSTRO_BIN_DIR,
#              BLOODSTRO_FROM_SOURCE=1 (skip the prebuilt binary), BLOODSTRO_TMP (download staging directory),
#              BLOODSTRO_NO_PREFETCH=1 (skip the package prefetch that speeds up the first build),
#              BLOODSTRO_ALLOW_UNVERIFIED=1 (install a release binary whose checksum cannot be verified)
set -eu

REPO=entrptaher/bloodstro
# The toolchain the committed package.lock pins (refs/tags/v0.0.19); a newer one rejects those ref pins.
BLOOD_VERSION=0.0.19
# Pinned to that tag: this installer is executed, so it must not move under us.
BLOOD_INSTALL_URL=https://github.com/anomalyco/blood/raw/refs/tags/v$BLOOD_VERSION/tools/install/install.sh
BLOOD_ROOT=$HOME/.blood
BLOOD_TOOLCHAIN=$BLOOD_ROOT/toolchains/v$BLOOD_VERSION
BIN_DIR=${BLOODSTRO_BIN_DIR:-$HOME/.blood/bin}
SRC=$HOME/.bloodstro/src
# $0 is the shell itself when this script is piped in (curl | sh), and then there is no checkout to build from.
ROOT=
case "$0" in
  */*|*.sh) [ -f "$0" ] && ROOT=$(cd "$(dirname "$0")" && pwd) ;;
esac
# Stage downloads on disk next to the install: /tmp is often a small RAM disk that a toolchain archive
# does not fit in, and the Blood installer honours TMPDIR.
TMPDIR=${BLOODSTRO_TMP:-$HOME/.bloodstro/tmp}
mkdir -p "$TMPDIR"
export TMPDIR
STAGE=$(mktemp -d "$TMPDIR/stage.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

say() { printf '%s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }
have_checkout() { [ -n "$ROOT" ] && [ -f "$ROOT/bloodstro/cli/scripts/build.sh" ]; }

# The same completeness test the Blood installer applies: a directory holding only the binary is a broken install.
toolchain_ok() {
  [ -x "$BLOOD_TOOLCHAIN/blood" ] && [ -s "$BLOOD_TOOLCHAIN/std-store/sysroot.k2" ]
}

# The prebuilt CLI is linked against glibc 2.34; an older system has to build it from source instead.
glibc_ok() {
  [ "$(uname -s)" = Linux ] || return 0
  v=$(getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}') || return 0
  [ -n "$v" ] || return 0
  major=${v%%.*}
  minor=${v#*.}
  minor=${minor%%.*}
  [ "$major" -gt 2 ] || { [ "$major" -eq 2 ] && [ "$minor" -ge 34 ]; }
}

install_blood() {
  have curl || { say "error: curl is required to download the Blood toolchain"; exit 1; }
  if ! toolchain_ok; then
    if have blood; then
      say "Blood is on PATH, but Bloodstro needs $BLOOD_VERSION; installing that toolchain next to it..."
      blood_flags=--no-default
    else
      say "Installing the Blood toolchain..."
      blood_flags=
    fi
    curl -fsSL --retry 3 "$BLOOD_INSTALL_URL" -o "$STAGE/blood-install.sh"
    # --root keeps an exported BLOOD_HOME from installing the toolchain where the launcher cannot find it.
    # shellcheck disable=SC2086
    sh "$STAGE/blood-install.sh" --version "$BLOOD_VERSION" --root "$BLOOD_ROOT" $blood_flags
  fi
  toolchain_ok || { say "error: $BLOOD_TOOLCHAIN is missing or incomplete after installing the toolchain"; exit 1; }
  # Everything below (package prefetch, a build from source, the launcher) runs the pinned toolchain.
  PATH=$BLOOD_TOOLCHAIN:$PATH
  export PATH
}

# Sets $FW, the framework tree the CLI will read. $1 = "checkout" lets this directory's checkout win over a fetch.
resolve_fw() {
  if [ -n "${BLOODSTRO_HOME:-}" ]; then
    FW=$BLOODSTRO_HOME
  elif [ "${1:-}" = checkout ] && have_checkout; then
    FW=$ROOT/bloodstro
  else
    FW=$SRC/bloodstro
  fi
}

doctor() {
  missing=0
  for tool in git curl clang; do
    if have "$tool"; then
      say "ok       $tool ($(command -v "$tool"))"
    else
      say "missing  $tool"
      missing=1
    fi
  done
  for tool in wasm-ld rsync brotli; do
    if have "$tool"; then
      say "ok       $tool ($(command -v "$tool"))"
    else
      case "$tool" in
        wasm-ld) say "optional wasm-ld not found (only projects with islands need it)" ;;
        rsync) say "optional rsync not found (only a build from source needs it)" ;;
        brotli) say "optional brotli not found (only used for smaller .br files)" ;;
      esac
    fi
  done
  if toolchain_ok; then
    say "ok       blood ($BLOOD_TOOLCHAIN/blood)"
  else
    say "missing  the pinned Blood v$BLOOD_VERSION toolchain at $BLOOD_TOOLCHAIN (run ./install.sh to install it)"
    missing=1
  fi
  if glibc_ok; then
    say "ok       glibc"
  else
    say "old      glibc is older than 2.34; the prebuilt CLI cannot run here, so install.sh builds from source"
  fi
  if [ -d "$FW/rt/src" ]; then
    say "ok       framework ($FW)"
  else
    say "missing  framework tree at $FW (run ./install.sh to fetch it)"
    missing=1
  fi
  if [ "$missing" -eq 1 ]; then
    say ""
    blood_hint_flags=
    have blood && blood_hint_flags=" --no-default"
    say "Blood:   curl -fsSL -o blood-install.sh $BLOOD_INSTALL_URL && sh blood-install.sh --version $BLOOD_VERSION --root $BLOOD_ROOT$blood_hint_flags"
    say "Clang:   install clang 16+ and lld from your package manager (for example: sudo apt-get install clang lld)"
    return 1
  fi
}

# Fresh shallow clone into $SRC. An earlier tree is swapped out only once the new one is in place, and a tree
# with local changes is kept as $SRC.old.<timestamp> instead of blocking the install.
fetch_tree() {
  have git || { say "error: git is required to fetch the framework tree"; return 1; }
  if [ -e "$SRC" ] && [ ! -d "$SRC/.git" ]; then
    say "error: $SRC exists and is not a bloodstro checkout; move it away and run again"
    return 1
  fi
  dirty=$(git -C "$SRC" status --porcelain 2>/dev/null || true)
  if [ -n "${1:-}" ] && [ -z "$dirty" ] && [ -d "$SRC/.git" ]; then
    # Already at the wanted tag: keep the tree, and with it a promoted seed and a running dev server.
    want=$(git ls-remote "https://github.com/$REPO.git" "refs/tags/$1^{}" 2>/dev/null | cut -f1)
    [ -n "$want" ] || want=$(git ls-remote "https://github.com/$REPO.git" "refs/tags/$1" 2>/dev/null | cut -f1)
    if [ -n "$want" ] && [ "$want" = "$(git -C "$SRC" rev-parse HEAD 2>/dev/null || echo none)" ]; then
      say "Framework tree is already at $1."
      return 0
    fi
  fi
  if [ -n "$dirty" ]; then
    say "note: $SRC has local changes; they are kept in $SRC.old.*"
  fi
  mkdir -p "$(dirname "$SRC")"
  rm -rf "$STAGE/src"
  if [ -n "${1:-}" ]; then
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$1" "https://github.com/$REPO.git" "$STAGE/src" || return 1
  else
    git clone --quiet --depth 1 "https://github.com/$REPO.git" "$STAGE/src" || return 1
  fi
  # One updater at a time: two installs swapping the same tree would leave neither in place.
  lock=$SRC.lock
  if ! mkdir "$lock" 2>/dev/null; then
    pid=$(cat "$lock/pid" 2>/dev/null || echo 0)
    case "$pid" in ''|*[!0-9]*) pid=0 ;; esac
    if [ "$pid" -gt 0 ] && kill -0 "$pid" 2>/dev/null; then
      say "error: another install (pid $pid) is updating $SRC; wait for it and run again"
      return 1
    fi
    rm -rf "$lock"
    mkdir "$lock" 2>/dev/null || return 1
  fi
  echo $$ > "$lock/pid"
  old=
  if [ -e "$SRC" ]; then
    old=$SRC.old.$(date +%s)
    mv "$SRC" "$old" || { rm -rf "$lock"; return 1; }
  fi
  if ! mv "$STAGE/src" "$SRC"; then
    [ -n "$old" ] && mv "$old" "$SRC"
    rm -rf "$lock"
    return 1
  fi
  [ -n "$old" ] && rm -rf "$old"
  rm -rf "$lock"
}

build_from_source() {
  if [ -z "${BLOODSTRO_HOME:-}" ] && ! have_checkout; then
    say "Fetching the framework sources into $SRC..."
    fetch_tree "" || exit 1
  fi
  resolve_fw checkout
  [ -f "$FW/cli/scripts/build.sh" ] || { say "error: no framework build script at $FW/cli/scripts/build.sh"; exit 1; }
  have rsync || { say "error: rsync is required to build from source"; exit 1; }
  say "Building bloodstro from source (a few minutes the first time)..."
  bash "$FW/cli/scripts/build.sh"
}

# A binary whose checksum cannot be checked is only installed when the user asks for exactly that.
unverified() {
  file=$1
  asset=$2
  why=$3
  if [ "${BLOODSTRO_ALLOW_UNVERIFIED:-0}" = "1" ]; then
    say "warning: $why; installing $asset unverified because BLOODSTRO_ALLOW_UNVERIFIED=1"
    return 0
  fi
  say "error: $why, so $asset cannot be verified"
  say "       set BLOODSTRO_ALLOW_UNVERIFIED=1 to install it anyway, or BLOODSTRO_FROM_SOURCE=1 to build from source"
  rm -f "$file"
  exit 1
}

# $3 is the release the asset came from, so the sums cannot come from a different release than the binary.
verify_checksum() {
  file=$1
  asset=$2
  base=$3
  if ! sums=$(curl -fsSL --retry 3 "$base/SHA256SUMS" 2>/dev/null); then
    unverified "$file" "$asset" "$base/SHA256SUMS could not be downloaded"
    return 0
  fi
  want=$(printf '%s\n' "$sums" | awk -v a="$asset" '$2 == a || $2 == "*" a { print $1; exit }')
  if [ -z "$want" ]; then
    say "$base/SHA256SUMS does not list $asset; not installing an unverified binary."
    return 1
  fi
  if have sha256sum; then
    got=$(sha256sum "$file" | cut -d' ' -f1)
  elif have shasum; then
    got=$(shasum -a 256 "$file" | cut -d' ' -f1)
  else
    unverified "$file" "$asset" "no sha256sum or shasum on this machine"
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
  if [ -n "${BLOODSTRO_HOME:-}" ]; then
    say "BLOODSTRO_HOME is set; building the CLI from $BLOODSTRO_HOME instead of installing a release binary."
    return 1
  fi
  asset=""
  case "$(uname -s):$(uname -m)" in
    Linux:x86_64) asset=bloodstro-linux-x64 ;;
    Linux:aarch64|Linux:arm64) asset=bloodstro-linux-arm64 ;;
    Darwin:arm64) asset=bloodstro-macos-arm64 ;;
    *) say "No prebuilt binary for $(uname -s) $(uname -m); building from source."; return 1 ;;
  esac
  if ! glibc_ok; then
    say "glibc is older than 2.34, which the prebuilt CLI needs; building from source instead."
    return 1
  fi
  # One release for everything: binary, checksums and framework tree come from the same tag.
  tag=$(release_tag) || { say "No published release found; building from source."; return 1; }
  base="https://github.com/$REPO/releases/download/$tag"
  if ! curl -fsSL --retry 3 --retry-delay 2 "$base/$asset" -o "$STAGE/$asset"; then
    code=$(curl -s -o /dev/null -w '%{http_code}' "$base/$asset")
    if [ "$code" = "404" ]; then
      say "Release $tag has no $asset; building from source."
      return 1
    fi
    say "error: downloading $base/$asset failed (HTTP $code); run again, or set BLOODSTRO_FROM_SOURCE=1 to build from source"
    exit 1
  fi
  if ! verify_checksum "$STAGE/$asset" "$asset" "$base"; then
    rm -f "$STAGE/$asset"
    say "Building from source instead."
    return 1
  fi
  # the framework tree has to be the one the binary was built from
  say "Fetching the framework tree of $tag..."
  fetch_tree "$tag" || return 1
  resolve_fw ""
  mkdir -p "$FW/cli/out" || return 1
  chmod +x "$STAGE/$asset"
  mv "$STAGE/$asset" "$FW/cli/out/bloodstro" || return 1
}

write_launcher() {
  mkdir -p "$BIN_DIR"
  # The CLI runs the Blood compiler, so the launcher has to put the pinned toolchain on PATH itself: a user who
  # never exported it should still be able to run bloodstro, and another Blood version must not win.
  blood_bin=$BLOOD_TOOLCHAIN
  [ -x "$blood_bin/blood" ] || blood_bin=$(dirname "$(command -v blood || echo "$HOME/.blood/bin/blood")")
  tmp_launcher=$(mktemp "$BIN_DIR/.bloodstro.XXXXXX")
  cat > "$tmp_launcher" <<EOF
#!/bin/sh
# bloodstro launcher written by install.sh: points the CLI at its framework tree and Blood toolchain.
BLOODSTRO_HOME=\${BLOODSTRO_HOME:-"$FW"}
export BLOODSTRO_HOME
PATH="$blood_bin:\$PATH"
export PATH
exec "$FW/cli/out/bloodstro" "\$@"
EOF
  chmod 755 "$tmp_launcher"
  mv "$tmp_launcher" "$BIN_DIR/bloodstro"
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
    say "  brew install llvm lld             # macOS; both are keg-only, so also put them on PATH:"
    say "  export PATH=\"\$(brew --prefix llvm)/bin:\$PATH\""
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
