# bloodstro (npm)

Runs the [Bloodstro](https://github.com/entrptaher/bloodstro) CLI through `npx`. The first run installs
Bloodstro with the repository's `install.sh`; after that the CLI starts directly.

```bash
npx --yes github:entrptaher/bloodstro new my-site
cd my-site
npx --yes github:entrptaher/bloodstro dev
```

## Requirements

- Linux x86-64 or arm64, or macOS on Apple Silicon
- Node 18 or newer, `git` and `curl`
- Clang 16+ and `wasm-ld` (`apt install clang lld` on Debian and Ubuntu); the CLI links your site's
  native code with them

The first run downloads the Blood toolchain, a prebuilt `bloodstro` binary for your platform and the
framework sources, which takes a few minutes. Later runs start immediately.

## What it installs

Everything goes under your home directory: the toolchain in `~/.blood`, the framework sources in
`~/.bloodstro/src` and the launcher in `~/.blood/bin`. Set `BLOODSTRO_BIN_DIR` to move the launcher and
`BLOODSTRO_FROM_SOURCE=1` to build the CLI from source instead of downloading it.

## Uninstall

```bash
rm -rf ~/.bloodstro ~/.blood/bin/bloodstro
```

## License

[MIT](https://github.com/entrptaher/bloodstro/blob/main/LICENSE). Bloodstro is pre-alpha: see the
[README](https://github.com/entrptaher/bloodstro#good-to-know) for the current limits.
