#!/usr/bin/env python3
"""Splits the minified lean loader into head, the 27 op entries and tail (assets/bloodstro-islands.parts.json), so a
page's loader can keep only the ops its islands can emit (the others become `0`). The split is checked: joining the
parts gives the minified file back byte for byte.
usage: loader-parts.py [MIN_JS] [OUT_JSON]"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
MIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "assets", "bloodstro-islands.min.js")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "assets", "bloodstro-islands.parts.json")
NOPS = 27
js = open(MIN).read().rstrip("\n")


def skip_string(s, i):
    q = s[i]
    i += 1
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if q == "`" and c == "$" and i + 1 < len(s) and s[i + 1] == "{":
            i = skip_balanced(s, i + 1) + 1
            continue
        if c == q:
            return i + 1
        i += 1
    raise ValueError("unterminated string")


def regex_ok(s, i):
    j = i - 1
    while j >= 0 and s[j] in " \n\t":
        j -= 1
    return j < 0 or s[j] in "(,=:[!&|?{};+-*%<>~^"


def skip_regex(s, i):
    i += 1
    cls = False
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "[":
            cls = True
        elif c == "]":
            cls = False
        elif c == "/" and not cls:
            i += 1
            while i < len(s) and s[i].isalpha():
                i += 1
            return i
        i += 1
    raise ValueError("unterminated regex")


def skip_balanced(s, i):
    """i at an opening bracket; returns the index of its closing bracket."""
    close = {"(": ")", "[": "]", "{": "}"}
    stack = [close[s[i]]]
    i += 1
    while i < len(s):
        c = s[i]
        if c in "\"'`":
            i = skip_string(s, i)
            continue
        if c == "/" and regex_ok(s, i):
            i = skip_regex(s, i)
            continue
        if c in close:
            stack.append(close[c])
        elif c in ")]}":
            if c != stack.pop():
                raise ValueError("bracket mismatch at %d" % i)
            if not stack:
                return i
        i += 1
    raise ValueError("unbalanced")


# the ops table is the array literal that starts with `[0,["`
start = js.index('[0,["')
end = skip_balanced(js, start)
body = js[start + 1:end]
items, i, last = [], 0, 0
while i < len(body):
    c = body[i]
    if c in "\"'`":
        i = skip_string(body, i)
        continue
    if c in "([{":
        i = skip_balanced(body, i) + 1
        continue
    if c == ",":
        items.append(body[last:i])
        last = i + 1
    i += 1
items.append(body[last:])
assert items[0] == "0", items[0]
ops = items[1:]
if ops and ops[-1] == "":
    ops = ops[:-1]
assert len(ops) == NOPS, "expected %d ops, found %d" % (NOPS, len(ops))
head, tail = js[:start] + "[0,", "]" + js[end + 1:]
assert head + ",".join(ops) + tail == js or head + ",".join(ops) + "," + tail == js, "reassembly differs"
sep_tail = tail if head + ",".join(ops) + tail == js else "," + tail


# features a page loader can leave out, located in the tail: [feature, text, replacement]; feature "" is always kept
import re
segs, rest = [], sep_tail
d = rest.find('import(')
while d >= 0 and '"client:"' not in rest[d:d + 40]:
    d = rest.find('import(', d + 1)
assert d >= 0, "custom directive import not found"
de = skip_balanced(rest, d + 6)
assert rest[de + 1:de + 6] == ".then", rest[de:de + 20]
de = skip_balanced(rest, de + 6)
segs.append(["", rest[:d], ""])
segs.append(["directive", rest[d:de + 1], "0"])
rest = rest[de + 1:]
m = re.search(r'if\((\w+)\.p=\(\)=>0,\1\.hasAttribute\("framework"\)\)\{', rest)
assert m, "framework branch not found"
fe = skip_balanced(rest, m.end() - 1)
segs.append(["", rest[:m.start()], ""])
segs.append(["framework", rest[m.start():fe + 1], m.group(1) + ".p=()=>0;"])
segs.append(["", rest[fe + 1:], ""])
assert "".join(x[1] for x in segs) == sep_tail
json.dump({"head": head, "ops": ops, "tail": sep_tail, "segs": segs}, open(OUT, "w"))
print("%s: %d ops, head %d B, tail %d B, features %s" % (OUT, len(ops), len(head), len(sep_tail), [x[0] for x in segs if x[0]]))
