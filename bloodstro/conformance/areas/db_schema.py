"""db: schema (item 1). The DDL Blood generates from define_db/define_table, diffed against the statements the real
@astrojs/db 0.21.3 runs for the same schema (core/queries.js), plus the schema validation messages."""
from lib import record
import _db

AREA = "db_schema"
DOC = "docs.astro.build/en/guides/astro-db/#table-configuration-reference (@astrojs/db 0.21.3 core/queries.js)"


class Suite:
    site = _db._Stub()

    def run(self):
        ok, log = _db.build_tool()
        okt, tlog = _db.blood_test()
        record(AREA, "unit tests (ddl_tests.blood) pass", "n/a", "all pass", okt and "failed=0" in tlog, tlog.strip().splitlines()[-1] if tlog.strip() else "", "blood test in ~/.cache/bs-db/ws")
        aok, aout, aerr = _db.astro_ref("_db_ref.mjs")
        if not (ok and aok):
            record(AREA, "recreate statements for a schema with every column type, defaults, references and indexes", DOC, "same as Astro", False,
                   "bsdb built=%s astro ok=%s %s %s" % (ok, aok, log[-300:], aerr[-300:]))
            return
        proj = _db.project("schema")
        rc, out, err = _db.tool("ddl", "--root", proj)
        theirs = aout.strip().splitlines()
        ours = out.strip().splitlines()
        record(AREA, "recreate statements for a schema with every column type, defaults, references and indexes", DOC,
               "%d statements, identical text" % len(theirs), rc == 0 and ours == theirs,
               "rc=%s ours=%r" % (rc, ours[:6]), "bsdb ddl --root %s vs node _db_ref.mjs (%s)" % (proj, err[-200:]))


def suites():
    return [Suite()]
