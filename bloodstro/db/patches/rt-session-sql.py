#!/usr/bin/env python3
"""Session driver "sql" (round 5 db item 10), rt side. Usage, from /home/ubuntu/dev:
    python3 bloodstro/db/patches/rt-session-sql.py bloodstro/rt/src/gate.blood
With `session: SessionConfig { enabled: true, driver: "sql" }`, rt leaves loading and saving the session to the generated
site code (db/patches/gen-db-scope.py, which stores it in the site database through bloodstro.db): `load_session` only
sets `ctx.session.enabled`, `save_session` does nothing, the session cookie options become public for the generated
code, and the server may run one worker per core (the database is shared, like the file driver). Idempotent."""
import sys

p = sys.argv[1]
s = open(p).read()
if 'driver == "sql"' in s:
    print("already applied"); sys.exit(0)


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit("pattern found %d times: %r" % (s.count(old), old[:90]))
    s = s.replace(old, new)


rep('    (cfg.session.enabled && cfg.session.driver != "file") || cfg.cache.enabled',
    '    (cfg.session.enabled && cfg.session.driver != "file" && cfg.session.driver != "sql") || cfg.cache.enabled')
rep('    ctx.session.enabled = st.cfg.session.enabled\n    if !st.cfg.session.enabled { return }\n',
    '    ctx.session.enabled = st.cfg.session.enabled\n    if !st.cfg.session.enabled { return }\n    // the generated site code loads "sql" sessions from the site database (bloodstro.db)\n    if st.cfg.session.driver == "sql" { return }\n')
rep('    if !st.cfg.session.enabled { return }\n    let s = ctx.session\n',
    '    if !st.cfg.session.enabled { return }\n    if st.cfg.session.driver == "sql" { return }\n    let s = ctx.session\n')
rep('fn session_cookie_options(st: State) -> bloodstro.rt.cookies.CookieOptions {',
    'pub fn session_cookie_options(st: State) -> bloodstro.rt.cookies.CookieOptions {')
open(p, "w").write(s)
print("applied")
