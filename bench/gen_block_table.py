#!/usr/bin/env python3
"""Prints the match arms of rt/src/fastpath.blood `is_block_at`: each block-level tag name of the minifier (<= 8 bytes)
packed little-endian into a u64, the way `pack_lc` packs a lowercased tag name."""
names = ["html","head","body","title","meta","link","base","noscript","template","div","p","ul","ol","li","dl","dt","dd","h1","h2","h3","h4","h5","h6","section","article","header","footer","nav","main","aside","address","hgroup","table","caption","colgroup","col","thead","tbody","tfoot","tr","td","th","form","fieldset","legend","figure","figcaption","blockquote","pre","hr","br","details","summary","dialog","menu","option","optgroup","datalist","!doctype"]
for n in sorted(x for x in names if len(x) <= 8):
    print(f"        0x{sum(c << (8 * i) for i, c in enumerate(n.encode())):x} => true, // {n}")
