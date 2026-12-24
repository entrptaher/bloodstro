#!/usr/bin/env python3
"""Blood 0.0.22 compatibility for rt (build-agent): pkg/http 0.0.22 adds the response body variant `SizedEmpty`, so the
exhaustive match in rt/src/middleware.blood response_text is rejected (non_exhaustive_match). A catch-all arm compiles
with 0.0.19 and 0.0.22. Idempotent. usage: rt-sizedempty.py <rt/src dir>"""
import os, sys
p = os.path.join(sys.argv[1], "middleware.blood")
s = open(p).read()
if "`.SizedEmpty`" in s:
    print("middleware.blood  already applied"); sys.exit(0)
OLD = '''        .Empty => "",
    }
}'''
NEW = '''        // `.Empty` and, from Blood 0.0.22's http, `.SizedEmpty`
        _ => "",
    }
}'''
assert s.count(OLD) == 1, "anchor not found: response_text match"
open(p, "w").write(s.replace(OLD, NEW, 1))
print("middleware.blood  1 edit")
