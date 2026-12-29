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

## Try it without installing anything

Open the repository in a [GitHub Codespace](https://codespaces.new/entrptaher/bloodstro). The
devcontainer in `.devcontainer/devcontainer.json` installs the native tools and runs `install.sh`
when the codespace is created, so `bloodstro` is set up in the terminal and port 4321 is forwarded
for `bloodstro dev`.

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
Blood 0.0.19, and the installer installs that toolchain under `~/.blood/toolchains/v0.0.19` whenever it
is missing — next to any other Blood version you already have, and without changing which version is
your default.

## Install

```text
git clone https://github.com/entrptaher/bloodstro
cd bloodstro
./install.sh
export PATH="$HOME/.blood/bin:$PATH"
```

What the installer does:

1. installs the pinned Blood 0.0.19 toolchain when it is not there yet — with `--no-default` when
   another `blood` is already on your `PATH`, so that version stays your default;
2. downloads the prebuilt `bloodstro` binary for your platform from the latest GitHub release — Linux
   x86-64, Linux arm64 and macOS arm64 — and verifies it against the release `SHA256SUMS` when the
   release publishes them; on another platform, or when no binary can be downloaded, it builds the CLI
   from source instead;
3. keeps a shallow checkout of the matching framework sources in `~/.bloodstro/src`, because the CLI
   compiles every site against those sources;
4. writes a `bloodstro` launcher into `~/.blood/bin` that points the CLI at that framework tree and puts
   the pinned toolchain first on its `PATH`, so `bloodstro` works without exporting anything else and
   never picks up a different Blood version.

Check the install:

```text
bloodstro version   # the CLI version
bloodstro info      # toolchain, framework tree, compile store and build seed
```

`bloodstro info` is also the first thing to look at when a build misbehaves: it shows which toolchain
and framework tree the CLI actually used.

## Other commands

```text
./install.sh doctor   # report missing prerequisites and how to install them
./install.sh build    # build the CLI from this checkout instead of using a release binary
```

`doctor` reports `clang`, `wasm-ld`, the pinned Blood toolchain and the framework tree; it exits with
status 1 when one of them is missing.

Any other argument prints the usage line and exits with status 2.

## Environment variables

| Variable | Effect |
|---|---|
| `BLOODSTRO_HOME` | use your own framework tree; nothing is fetched |
| `BLOODSTRO_BIN_DIR` | directory the launcher is written to (default `~/.blood/bin`) |
| `BLOODSTRO_FROM_SOURCE=1` | skip the prebuilt binary and build from source |
| `BLOODSTRO_TMP` | where downloads are staged (default `~/.bloodstro/tmp`, so a small or RAM-backed `/tmp` cannot break the install) |
| `BLOODSTRO_NO_PREFETCH=1` | skip the package prefetch; the first build then downloads the packages itself |

## Build times

The installer prefetches the framework's packages, so the first build of a new machine takes about 9
seconds instead of 16. Every later build is incremental: on the machine we measured, a second project
built in 0.4 seconds and an unchanged rebuild of the demo site in 0.9 seconds.

For an even faster first build you can precompile the framework once:

```text
cd ~/.bloodstro/src/bloodstro && bash cli/scripts/seed.sh
```

That takes about 38 seconds and 321 MB, and brings the first build down to 3.6 seconds. It is worth
it when you create many projects; for one site the plain install is faster overall. Rerun it after a
toolchain or framework update, otherwise it only saves less.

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
