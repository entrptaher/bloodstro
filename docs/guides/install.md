# Install

Bloodstro ships as the `bloodstro` CLI plus the framework sources that the CLI compiles your site
against. `install.sh` in the repository root sets up both.

## Try it with npx

```text
npx --yes github:entrptaher/bloodstro new my-site
cd my-site
npx --yes github:entrptaher/bloodstro dev
```

`npx` fetches the CLI from GitHub, so there is no npm account or registry involved. The first run
runs the same `install.sh` described below, so the prerequisites are the same; after that the CLI
starts straight away.

## Prerequisites

| Needs | Why |
|---|---|
| Linux x86-64 or arm64 (glibc 2.27+) or macOS 15+ on Apple Silicon | what the Blood toolchain supports |
| Clang 16+ | Blood links native code with it |
| `wasm-ld` | only for projects with islands (they compile to `wasm32`) |
| `git` | fetches the framework sources |
| `rsync` | needed when the CLI is built from source |
| `brotli` command (optional) | smaller `.br` files in `dist/` (a built-in encoder is used otherwise) |

On Debian and Ubuntu the native tools come from `apt install clang lld`. Bloodstro is built against
Blood 0.0.19; the installer installs that toolchain for you when `blood` is not on `PATH`.

## Install

```text
git clone https://github.com/entrptaher/bloodstro
cd bloodstro
./install.sh
export PATH="$HOME/.blood/bin:$PATH"
```

What the installer does:

1. installs the Blood toolchain if `blood` is missing;
2. downloads the prebuilt `bloodstro` binary for your platform from the latest GitHub release — Linux
   x86-64, Linux arm64 and macOS arm64 — and verifies it against the release `SHA256SUMS` when the
   release publishes them; on another platform, or when no binary can be downloaded, it builds the CLI
   from source instead;
3. keeps a shallow checkout of the matching framework sources in `~/.bloodstro/src`, because the CLI
   compiles every site against those sources;
4. writes a `bloodstro` launcher into `~/.blood/bin` that points the CLI at that framework tree and puts
   the Blood toolchain on its `PATH`, so `bloodstro` works without exporting anything else.

Check the install:

```text
bloodstro version
blood --version
```

## Other commands

```text
./install.sh doctor   # report missing prerequisites and how to install them
./install.sh build    # build the CLI from this checkout instead of using a release binary
```

Any other argument prints the usage line and exits with status 2.

## Environment variables

| Variable | Effect |
|---|---|
| `BLOODSTRO_HOME` | use your own framework tree; nothing is fetched |
| `BLOODSTRO_BIN_DIR` | directory the launcher is written to (default `~/.blood/bin`) |
| `BLOODSTRO_FROM_SOURCE=1` | skip the prebuilt binary and build from source |
| `BLOODSTRO_TMP` | where downloads are staged (default `~/.bloodstro/tmp`, so a small or RAM-backed `/tmp` cannot break the install) |

## Uninstall

```text
rm -rf ~/.bloodstro ~/.blood/bin/bloodstro
```

The Blood toolchain in `~/.blood` is left alone; remove it too if nothing else on your machine uses it.

## Next

```text
bloodstro new my-site && cd my-site && bloodstro dev
```

Continue with [Getting started](getting-started.md).
