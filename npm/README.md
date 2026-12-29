# bloodstro (npm)

Runs the [Bloodstro](https://github.com/entrptaher/bloodstro) CLI through `npx`. The first run installs
Bloodstro with the `install.sh` that ships in this package; after that the CLI starts directly.

```bash
npx --yes github:entrptaher/bloodstro new my-site
cd my-site
npx --yes github:entrptaher/bloodstro dev
```

## Requirements

- Linux x86-64 or arm64 with glibc 2.34 or newer, or macOS on Apple Silicon (on an older Linux the CLI is
  built from source instead of downloaded)
- Node 18 or newer, `git` and `curl`
- Clang 16+ and `wasm-ld` (`apt install clang lld` on Debian and Ubuntu); the CLI links your site's
  native code with them

The first run downloads the Blood toolchain, a prebuilt `bloodstro` binary for your platform and the
framework sources, which takes a few minutes. Later runs start immediately.

## What it installs

Everything goes under your home directory: the toolchain in `~/.blood`, the framework sources in
`~/.bloodstro/src` and the launcher in `~/.blood/bin`. Set `BLOODSTRO_BIN_DIR` to move the launcher and
`BLOODSTRO_FROM_SOURCE=1` to build the CLI from source instead of downloading it. A release binary is
only installed when its checksum can be verified against the release's `SHA256SUMS`
(`BLOODSTRO_ALLOW_UNVERIFIED=1` overrides that).

`npx` installs only when no working launcher is there yet. To move to a newer release, run
`./install.sh` from a checkout, or remove `~/.bloodstro` and `~/.blood/bin/bloodstro` and run `npx` again.

## Uninstall

```bash
rm -rf ~/.bloodstro ~/.blood/bin/bloodstro
```

## License

[MIT](https://github.com/entrptaher/bloodstro/blob/main/LICENSE). Bloodstro is pre-alpha: see the
[README](https://github.com/entrptaher/bloodstro#good-to-know) for the current limits.
