#!/usr/bin/env python3
"""Adds the platform config keys to rt `Config` (rt/src/config.blood) so a config that sets them compiles.
usage: platform-rt-config-fields.py <cli/src dir>   (rt is found as ../../rt/src). Idempotent.
The CLI reads the same keys from the config text (cli/src/project.blood parse_cfg); the server ignores them."""
import os, sys
path = os.path.join(sys.argv[1], "..", "..", "rt", "src", "config.blood")
text = open(path).read()
if "pub src_dir" in text:
    print("rt Config already has the platform keys"); sys.exit(0)
anchor = "    pub secret_key: str = \"\"\n}"
assert anchor in text, "Config.secret_key anchor not found"
fields = '''    pub secret_key: str = ""
    /// Astro `srcDir` (relative to the project root). Read by the CLI.
    pub src_dir: str = "src"
    /// Astro `publicDir`. Read by the CLI.
    pub public_dir: str = "public"
    /// Astro `outDir`. Read by the CLI.
    pub out_dir: str = "dist"
    /// Astro `cacheDir`: generated sources, binaries and assets (default `.bloodstro`). Read by the CLI.
    pub cache_dir: str = ".bloodstro"
    /// Astro `build.assets`: directory for fingerprinted files under the output (default `_bs`). Read by the CLI.
    pub build_assets: str = "_bs"
    /// Astro `build.assetsPrefix`: CDN origin or path put in front of asset URLs. Read by the CLI.
    pub assets_prefix: str = ""
    /// Astro `build.serverEntry`: file name of the server binary in `<out_dir>/server`. Read by the CLI.
    pub server_entry: str = "server"
    /// Astro `build.inlineStylesheets`: `"always"`, `"never"`, `"auto"` or `""` (use `inline_limit`). Read by the CLI.
    pub inline_stylesheets: str = ""
}'''
open(path, "w").write(text.replace(anchor, fields, 1))
print("rt Config: added 8 platform keys")
