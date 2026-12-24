#!/usr/bin/env python3
"""Adds the platform config keys to rt `Config` (rt/src/config.blood) so a config that sets them compiles.
usage: platform-rt-config-fields.py <cli/src dir>   (rt is found as ../../rt/src). Idempotent, field by field.
The CLI reads the same keys from the config text (cli/src/project.blood parse_cfg); the server ignores them."""
import os, sys
path = os.path.join(sys.argv[1], "..", "..", "rt", "src", "config.blood")
text = open(path).read()
FIELDS = [
    ("src_dir", "    /// Astro `srcDir` (relative to the project root). Read by the CLI.\n    pub src_dir: str = \"src\"\n"),
    ("public_dir", "    /// Astro `publicDir`. Read by the CLI.\n    pub public_dir: str = \"public\"\n"),
    ("out_dir", "    /// Astro `outDir`. Read by the CLI.\n    pub out_dir: str = \"dist\"\n"),
    ("cache_dir", "    /// Astro `cacheDir`: generated sources, binaries and assets (default `.bloodstro`). Read by the CLI.\n    pub cache_dir: str = \".bloodstro\"\n"),
    ("build_assets", "    /// Astro `build.assets`: directory for fingerprinted files under the output (default `_bs`). Read by the CLI.\n    pub build_assets: str = \"_bs\"\n"),
    ("assets_prefix", "    /// Astro `build.assetsPrefix`: CDN origin or path put in front of asset URLs. Read by the CLI.\n    pub assets_prefix: str = \"\"\n"),
    ("server_entry", "    /// Astro `build.serverEntry`: file name of the server binary in `<out_dir>/server`. Read by the CLI.\n    pub server_entry: str = \"server\"\n"),
    ("inline_stylesheets", "    /// Astro `build.inlineStylesheets`: `\"always\"`, `\"never\"`, `\"auto\"` or `\"\"` (use `inline_limit`). Read by the CLI.\n    pub inline_stylesheets: str = \"\"\n"),
    ("adapter", "    /// Static host adapter: `\"netlify\"`, `\"vercel\"`, `\"cloudflare\"` or `\"\"`. Read by the CLI (the files each host reads).\n    pub adapter: str = \"\"\n"),
    ("dev_toolbar", "    /// Dev toolbar in `bloodstro dev` (Astro `devToolbar.enabled`). Read by the CLI.\n    pub dev_toolbar: bool = true\n"),
    ("integrations", "    /// Namespaces of the integration modules under `integrations/` (`[\"site.integrations.robots\"]`). Run by the CLI.\n    pub integrations: Vec<str> = []\n"),
]
anchor = "    pub secret_key: str = \"\"\n"
assert anchor in text, "Config.secret_key anchor not found"
add = "".join(body for name, body in FIELDS if "pub %s:" % name not in text)
if not add:
    print("rt Config already has the platform keys"); sys.exit(0)
open(path, "w").write(text.replace(anchor, anchor + add, 1))
print("rt Config: added %d platform keys" % add.count("pub "))
