"""Schemas as data: one spec renders to a Blood db/config.blood and to the equivalent Astro db/config.ts, so a scenario can
be run through both implementations.
spec = [(table, [(column, type, opts)], {indexes: [(on, unique, name|None)], fks: [(cols, table, cols)], deprecated: bool})]
opts: pk, optional, unique, default (str|int|float|bool), ref=(table, column), deprecated"""


def _blood_col(name, ty, o):
    s = 'bloodstro.db.%s("%s")' % (ty, name)
    if o.get("pk"): s += ".primary_key()"
    if o.get("optional"): s += ".optional()"
    if o.get("unique"): s += ".unique()"
    if o.get("deprecated"): s += ".deprecated()"
    if "default" in o:
        d = o["default"]
        if isinstance(d, bool): s += ".default_bool(%s)" % ("true" if d else "false")
        elif isinstance(d, int): s += ".default_int(%d)" % d
        elif isinstance(d, float): s += ".default_float(%r)" % d
        else: s += '.default_str("%s")' % d
    if o.get("ref"): s += '.references("%s", "%s")' % o["ref"]
    return s


def blood(spec):
    tabs = []
    for name, cols, extra in spec:
        t = 'bloodstro.db.define_table("%s", [\n            %s,\n        ])' % (name, ",\n            ".join(_blood_col(*c) for c in cols))
        for on, uniq, iname in extra.get("indexes", []):
            onl = "[%s]" % ", ".join('"%s"' % c for c in on)
            t += (".named_index(\"%s\", %s, %s)" % (iname, onl, "true" if uniq else "false")) if iname else (".index(%s, %s)" % (onl, "true" if uniq else "false"))
        for cols_, rt, rcols in extra.get("fks", []):
            t += '.foreign_key([%s], "%s", [%s])' % (", ".join('"%s"' % c for c in cols_), rt, ", ".join('"%s"' % c for c in rcols))
        if extra.get("deprecated"): t += ".deprecate()"
        tabs.append(t)
    return "namespace db.config\n\npub fn config() -> bloodstro.db.DbConfig {\n    bloodstro.db.define_db([\n        %s,\n    ])\n}\n" % ",\n        ".join(tabs)


def _ts_col(name, ty, o):
    f = []
    if o.get("pk"): f.append("primaryKey: true")
    if o.get("optional"): f.append("optional: true")
    if o.get("unique"): f.append("unique: true")
    if o.get("deprecated"): f.append("deprecated: true")
    if "default" in o:
        d = o["default"]
        f.append("default: %s" % ("true" if d is True else "false" if d is False else repr(d) if not isinstance(d, str) else "'%s'" % d))
    if o.get("ref"): f.append("references: () => %s.columns.%s" % o["ref"])
    return "%s: column.%s({ %s })" % (name, ty, ", ".join(f))


def ts(spec, source='astro:db'):
    out = ["import { column, defineDb, defineTable } from '%s';" % source]
    for name, cols, extra in spec:
        idx = []
        for on, uniq, iname in extra.get("indexes", []):
            o = "on: %s" % ("[%s]" % ", ".join("'%s'" % c for c in on))
            if uniq: o += ", unique: true"
            if iname: o += ", name: '%s'" % iname
            idx.append("{ %s }" % o)
        fks = ["{ columns: [%s], references: () => [%s] }" % (", ".join("'%s'" % c for c in cs), ", ".join("%s.columns.%s" % (rt, c) for c in rcs)) for cs, rt, rcs in extra.get("fks", [])]
        extras = ""
        if idx: extras += ", indexes: [%s]" % ", ".join(idx)
        if fks: extras += ", foreignKeys: [%s]" % ", ".join(fks)
        if extra.get("deprecated"): extras += ", deprecated: true"
        out.append("const %s = defineTable({ columns: { %s }%s });" % (name, ", ".join(_ts_col(*c) for c in cols), extras))
    out.append("export default defineDb({ tables: { %s } });" % ", ".join(n for n, _, _ in spec))
    return "\n".join(out) + "\n"
