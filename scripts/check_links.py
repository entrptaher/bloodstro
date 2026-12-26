#!/usr/bin/env python3
"""Verify that relative markdown links in tracked .md files point to files that exist.

Usage: python3 scripts/check_links.py
"""
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|\[[^\]]+\]:\s*(\S+)")


def tracked_markdown(root):
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "*.md"], capture_output=True, text=True, check=True
    ).stdout
    return [line for line in out.splitlines() if line]


def targets(text):
    in_fence = None
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence = stripped[:3]
            if in_fence is None:
                in_fence = fence
            elif in_fence == fence:
                in_fence = None
            continue
        if in_fence is not None:
            continue
        line = re.sub(r"`[^`]*`", "", line)
        for m in LINK_RE.finditer(line):
            yield (m.group(1) or m.group(2)).strip("<>")


def main():
    root = Path(__file__).resolve().parents[1]
    bad = []
    checked = 0
    for rel in tracked_markdown(root):
        path = root / rel
        if not path.is_file():
            continue
        for target in targets(path.read_text(encoding="utf-8")):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith(("#", "/")):
                continue
            file_part = unquote(target.split("#", 1)[0])
            if not file_part or "*" in file_part or "<" in file_part:
                continue
            checked += 1
            dest = (path.parent / file_part).resolve() if not file_part.startswith("/") else root / file_part.lstrip("/")
            if not dest.exists():
                bad.append("%s -> %s" % (rel, target))
    if bad:
        print("broken relative links (%d):" % len(bad))
        for b in bad:
            print("  " + b)
        return 1
    print("ok: %d relative links resolve in tracked markdown files" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
