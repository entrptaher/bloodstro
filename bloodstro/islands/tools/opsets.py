#!/usr/bin/env python3
"""Which loader ops an island can emit: parses client/ctx.blood (`pub fn Ctx.<m>` bodies, the OP_* they write and the Ctx
methods they call, transitively) and client/ops.blood (OP_* numbers), then scans island sources for `ctx.<m>(` calls.
usage: opsets.py ISLAND.blood...  -> prints the sorted op numbers (comma separated) the islands need."""
import re, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.join(HERE, "..", "client")

def tables(client=CLIENT):
    ops = {m.group(1): int(m.group(2)) for m in re.finditer(r"pub const (OP_[A-Z_]+): u8 = (\d+)", open(os.path.join(client, "ops.blood")).read())}
    src = open(os.path.join(client, "ctx.blood")).read()
    bodies = {}
    for m in re.finditer(r"(?:pub |priv )?fn Ctx\.([a-z_0-9]+)\(", src):
        start = src.index("{", m.end())
        depth, i = 0, start
        while i < len(src):
            if src[i] == "{": depth += 1
            elif src[i] == "}":
                depth -= 1
                if depth == 0: break
            i += 1
        bodies[m.group(1)] = src[start:i]
    direct = {k: {ops[o] for o in re.findall(r"\b(OP_[A-Z_]+)\b", b) if o in ops} for k, b in bodies.items()}
    calls = {k: set(re.findall(r"\bc\.([a-z_0-9]+)\(", b)) for k, b in bodies.items()}
    def closure(k, seen=None):
        seen = seen or set()
        if k in seen: return set()
        seen.add(k)
        r = set(direct.get(k, ()))
        for c in calls.get(k, ()): r |= closure(c, seen)
        return r
    return {k: closure(k) for k in bodies}

def island_ops(paths, client=CLIENT):
    t = tables(client)
    out = set()
    for p in paths:
        for m in set(re.findall(r"\bctx\.([a-z_0-9]+)\(", open(p).read())):
            if m not in t: return None   # unknown method: keep every op
            out |= t[m]
    return sorted(out)

if __name__ == "__main__":
    r = island_ops(sys.argv[1:])
    print("all" if r is None else ",".join(map(str, r)))
