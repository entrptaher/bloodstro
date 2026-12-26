#!/usr/bin/env bash
# Installs the bloodstro CLI.
#
#   ./install.sh          install the CLI (prebuilt release when there is one, otherwise build from source)
#   ./install.sh doctor   report missing prerequisites and how to install them
#   ./install.sh build    build the CLI from this checkout
#
# A downloaded release binary is checked against the release SHA256SUMS when they are published.
# Environment: BLOODSTRO_BIN_DIR (default ~/.blood/bin), BLOODSTRO_FROM_SOURCE=1 (skip the prebuilt binary)
set -eu

REPO=entrptaher/bloodstro
BLOOD_INSTALL_URL=https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
BIN_DIR=${BLOODSTRO_BIN_DIR:-$HOME/.blood/bin}
ROOT=$(cd "$(dirname "$0")" && pwd)

say() { printf '%s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

install_blood() {
  if have blood; then return 0; fi
  say "Installing the Blood toolchain..."
  tmp=$(mktemp -d)
  curl -fsSL "$BLOOD_INSTALL_URL" -o "$tmp/install.sh"
  sh "$tmp/install.sh"
  rm -rf "$tmp"
  PATH="$HOME/.blood/bin:$PATH"
  export PATH
  have blood || { say "error: blood is still not on PATH after installing it"; exit 1; }
}

doctor() {
  missing=0
  for tool in blood clang wasm-ld; do
    if have "$tool"; then
      say "ok       $tool ($(command -v "$tool"))"
    else
      say "missing  $tool"
      missing=1
    fi
  done
  if have brotli; then
    say "ok       brotli (optional)"
  else
    say "optional brotli not found (only used for smaller .br files)"
  fi
  if [ "$missing" -eq 1 ]; then
    say ""
    say "Blood:   curl -fsSLO $BLOOD_INSTALL_URL && sh install.sh"
    say "Clang:   install clang 16+ and lld from your package manager (for example: sudo apt-get install clang lld)"
    return 1
  fi
}

ensure_checkout() {
  if [ -f "$ROOT/bloodstro/cli/scripts/build.sh" ]; then return 0; fi
  tmp=$(mktemp -d)
  git clone --depth 1 "https://github.com/$REPO.git" "$tmp/bloodstro"
  ROOT=$tmp/bloodstro
}

build_from_source() {
  ensure_checkout
  say "Building bloodstro from source (a few minutes the first time)..."
  bash "$ROOT/bloodstro/cli/scripts/build.sh"
  mkdir -p "$BIN_DIR"
  cp "$ROOT/bloodstro/cli/out/bloodstro" "$BIN_DIR/bloodstro"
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

install_prebuilt() {
  if [ "${BLOODSTRO_FROM_SOURCE:-0}" = "1" ]; then return 1; fi
  asset=""
  case "$(uname -s):$(uname -m)" in
    Linux:x86_64) asset=bloodstro-linux-x64 ;;
    Linux:aarch64|Linux:arm64) asset=bloodstro-linux-arm64 ;;
    Darwin:arm64) asset=bloodstro-macos-arm64 ;;
    *) return 1 ;;
  esac
  mkdir -p "$BIN_DIR"
  curl -fsSL "https://github.com/$REPO/releases/latest/download/$asset" -o "$BIN_DIR/bloodstro.tmp" || return 1
  verify_checksum "$BIN_DIR/bloodstro.tmp" "$asset"
  chmod +x "$BIN_DIR/bloodstro.tmp"
  mv "$BIN_DIR/bloodstro.tmp" "$BIN_DIR/bloodstro"
}

case "${1:-}" in
  doctor) doctor; exit $? ;;
  build) install_blood; build_from_source ;;
  "")
    install_blood
    if ! install_prebuilt; then
      say "No prebuilt binary for this platform; building from source."
      build_from_source
    fi
    ;;
  *) say "usage: ./install.sh [doctor|build]"; exit 2 ;;
esac

say ""
say "Installed $BIN_DIR/bloodstro"
say "Add it to your PATH:  export PATH=\"$BIN_DIR:\$PATH\""
say ""
say "  bloodstro new my-site && cd my-site && bloodstro dev"
