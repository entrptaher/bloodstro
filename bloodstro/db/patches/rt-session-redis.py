#!/usr/bin/env python3
"""Session driver "redis" (round 5 db item 10), rt side. Usage, from the repo root (after rt-session-sql.py):
    python3 bloodstro/db/patches/rt-session-redis.py bloodstro/rt/src/gate.blood bloodstro/rt/src/config.blood
With `session: SessionConfig { enabled: true, driver: "redis" }` rt leaves loading and saving the session to the generated
site code (db/patches/gen-redis-session.py), exactly like driver "sql": `load_session` only sets `ctx.session.enabled`,
`save_session` does nothing, and the server may run one worker per core (Redis is shared). Idempotent."""
import sys

g, c = sys.argv[1], sys.argv[2]
s = open(g).read()
if 'driver == "redis"' in s:
    print("already applied"); sys.exit(0)
if s.count('st.cfg.session.driver == "sql" { return }') != 2:
    sys.exit("apply rt-session-sql.py first")
s = s.replace('st.cfg.session.driver == "sql" { return }', '(st.cfg.session.driver == "sql" || st.cfg.session.driver == "redis") { return }')
old = 'cfg.session.driver != "file" && cfg.session.driver != "sql"'
if s.count(old) != 1:
    sys.exit("needs_single_worker pattern not found")
s = s.replace(old, 'cfg.session.driver != "file" && cfg.session.driver != "sql" && cfg.session.driver != "redis"')
s = s.replace("// the generated site code loads \"sql\" sessions from the site database (bloodstro.db)", "// the generated site code loads \"sql\" sessions from the site database (bloodstro.db) and \"redis\" ones from Redis")
open(g, "w").write(s)
t = open(c).read()
t = t.replace('or `"sql"` (the site\n    /// database through bloodstro.db; the generated site code loads and saves it, db/patches/gen-db-scope.py).',
              'or `"sql"` (the site\n    /// database through bloodstro.db; the generated site code loads and saves it, db/patches/gen-db-scope.py), or `"redis"`\n    /// (one key per session in the Redis at BLOODSTRO_REDIS_URL / REDIS_URL, db/patches/gen-redis-session.py).')
open(c, "w").write(t)
print("applied")
