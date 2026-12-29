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
starts straight away. `npx` resolves the package from GitHub on every run, and it does not update an
install that is already there: run `./install.sh` again to move to a newer release.

## Try it without installing anything

Open the repository in a [GitHub Codespace](https://codespaces.new/entrptaher/bloodstro). The
devcontainer in `.devcontainer/devcontainer.json` installs the native tools and runs
`install.sh build` when the codespace is created, so `bloodstro` is built from the branch you opened
and port 4321 is forwarded for `bloodstro dev`.

## Prerequisites

| Needs | Why |
|---|---|
| Linux x86-64 or arm64 with glibc 2.34 or newer (Ubuntu 22.04, Debian 12, RHEL 9), or macOS 15+ on Apple Silicon | the prebuilt CLI is linked against glibc 2.34; on an older Linux the installer builds the CLI from source instead |
| Clang 16+ | Blood links native code with it |
| `wasm-ld` | only for projects with islands (they compile to `wasm32`) |
| `git` | fetches the framework sources |
| `curl` | downloads the toolchain and the CLI |
| `rsync` | needed when the CLI is built from source |
| Node 18+ | only for the `npx` path |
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
   x86-64, Linux arm64 and macOS arm64 — and verifies it against that release's `SHA256SUMS`; on another
   platform, on a Linux older than glibc 2.34, or when that release has no binary for your platform, it
   builds the CLI from source instead. A binary whose checksum cannot be checked (the sums cannot be
   downloaded, or the machine has neither `sha256sum` nor `shasum`) is not installed unless you set
   `BLOODSTRO_ALLOW_UNVERIFIED=1`, and a binary that the release does not list is never installed;
3. keeps a shallow checkout of the matching framework sources in `~/.bloodstro/src`, because the CLI
   compiles every site against those sources;
4. writes a `bloodstro` launcher into `~/.blood/bin` that points the CLI at that framework tree and puts
   the pinned toolchain first on its `PATH`, so `bloodstro` works without exporting anything else and
   never picks up a different Blood version.

Running the installer again is safe: a tree that is already at the release tag is left alone, so a
promoted seed and a running dev server survive; the framework tree is swapped only after the new one
is in place, and a tree with local changes is kept as `~/.bloodstro/src.old.<timestamp>` instead of
blocking the install.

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

`doctor` reports `git`, `curl`, `clang`, the pinned Blood toolchain and the framework tree, and exits
with status 1 when one of them is missing; `wasm-ld`, `rsync` and `brotli` are reported as optional.
When another `blood` is on your `PATH`, its hint line keeps that version as your default with
`--no-default`.

Any other argument prints the usage line and exits with status 2.

## Environment variables

| Variable | Effect |
|---|---|
| `BLOODSTRO_HOME` | use your own framework tree; the CLI is then built from that tree and nothing is downloaded |
| `BLOODSTRO_BIN_DIR` | directory the launcher is written to (default `~/.blood/bin`) |
| `BLOODSTRO_FROM_SOURCE=1` | skip the prebuilt binary and build from source |
| `BLOODSTRO_ALLOW_UNVERIFIED=1` | install a release binary whose checksum cannot be verified |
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
