#!/usr/bin/env python3
"""rt Config field `precompress` (build-agent, SCOREBOARD #11). Idempotent.
usage: rt-precompress.py <rt/src dir>
config.blood: `pub precompress: bool = false` after compress_html. A static build writes no .br/.gz copies, like
              Astro; `precompress: true` (or `bloodstro build --precompress`, BLOODSTRO_PRECOMPRESS=1) writes them for
              hosts that serve precompressed files. Server output always has them (the bloodstro server serves them
              instead of compressing per request). The site never reads it: the CLI parses it from the config file."""
import os, sys

p = os.path.join(sys.argv[1], "config.blood")
s = open(p).read()
if "pub precompress: bool" in s:
    print("config.blood  already applied")
    sys.exit(0)
OLD = "    pub compress_html: bool = true\n"
NEW = OLD + '''    /// `.br`/`.gz` copies next to static output files (Astro writes none). Server output always has them. Read by the CLI.
    pub precompress: bool = false
'''
assert s.count(OLD) == 1, "anchor not found: compress_html"
s = s.replace(OLD, NEW, 1)
open(p, "w").write(s)
print("config.blood  1 edit")
