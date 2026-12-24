#!/usr/bin/env python3
"""EXPERIMENT (build-agent, SCOREBOARD #13): incremental staging of added declarations in the Blood compiler
(_ref/blood 0263e03, MIT; apply to a COPY, never to _ref/blood). Idempotent. Not compiled or tested yet: building the
compiler needs the lead's idle-machine window (GAPS.md "[build/blood] Cold-build memory", build command there).
usage: blood-staging-experiment.py <copy of _ref/blood>

(A) compiler/drive/session/edit.blood:299: a changed layout (new files) under `blood build` (`demand is .Image`)
    returned to a full stage before admission was tried. The experiment lets it reach checkout_edit_finish, whose
    own checks still refuse what it cannot extend (then the fallback is the same full stage as before).
(B) compiler/ingest/checkout.blood:234-277 checkout_admit_added: born declarations were admitted only for files the
    catalog never held; now also for plain functions/tests added to an edited file (declarations already matched
    by checkout_match_edited are skipped), and edit.blood:711 accepts born bindings in those files.
Expected (agent/ceil.sh cases, blood --self-profile-json): "one pub fn appended" and "one new file with one plain fn"
go from `pending_decl`/`layout_changed` (stage +315 MB, fallback_full_stage 1.6 s) to `none`. A site's first build
still re-stages: its new files hold structs/impls, which checkout_plain_item (checkout.blood:294-306) refuses, and the
cold peak is set by emit anyway (cli/BUILD_PERF.md: ceiling of this fix about 1.6 s CPU and <= 20 MB)."""
import os, sys

root = sys.argv[1]


def edit(rel, pairs):
    p = os.path.join(root, rel)
    s = open(p).read()
    n = 0
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, "%s: anchor not found or not unique: %r" % (rel, old[:70])
        s = s.replace(old, new, 1)
        n += 1
    open(p, "w").write(s)
    print("%-40s %d edit(s)" % (rel, n))


edit("compiler/drive/session/edit.blood", [
    ("        if rule != blood.ingest.CommitRule.WhenClean || demand is .Image || !qv2_mounted_layout_ok(lib) { return .None }",
     "        // EXPERIMENT (bloodstro): `blood build` (.Image) may admit added files too\n"
     "        if rule != blood.ingest.CommitRule.WhenClean || !qv2_mounted_layout_ok(lib) { return .None }"),
    ("        if !added.contains(b.path) { return .None }\n",
     "        // EXPERIMENT (bloodstro): born declarations may also live in an edited file\n"),
])

edit("compiler/ingest/checkout.blood", [
    ("""        let path = b.units[i].path
        if !added.contains(path) { continue }
        let .Some(s) = b.surfaces[i] else { return .None }
        let info = b.infos[i]
        if info.lin_count.to_u64() != s.items.len() || info.decls.len() != s.items.len() { return .None }
        for it in s.items { if !checkout_plain_item(it) { return .None } }""",
     """        let path = b.units[i].path
        // EXPERIMENT (bloodstro): also an edited file's added plain functions/tests
        let edited_only = !added.contains(path)
        if edited_only && !b.edited.contains(path) { continue }
        let .Some(s) = b.surfaces[i] else { return .None }
        let info = b.infos[i]
        if info.lin_count.to_u64() != s.items.len() || info.decls.len() != s.items.len() { return .None }
        if !edited_only { for it in s.items { if !checkout_plain_item(it) { return .None } } }"""),
    ("""        for j in 0..info.decls.len() {
            let d = info.decls[j]
            if is_spoofed_private_key(d.key, d.store_name) { return .None }""",
     """        for j in 0..info.decls.len() {
            let d = info.decls[j]
            if edited_only {
                // matched by checkout_match_edited: an existing declaration, not a born one
                if b.pending.get_cloned(d.store_name) is .None { continue }
                if !checkout_plain_item(s.items[d.item_idx.to_u64()]) { return .None }
            }
            if is_spoofed_private_key(d.key, d.store_name) { return .None }"""),
])
