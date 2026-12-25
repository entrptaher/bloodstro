#!/usr/bin/env python3
"""Incremental staging patch for Blood v0.0.19 (upstream commit 2d107f137191b2c89b36998034017627a48fbf34, MIT).
Apply to a PRIVATE source copy, never to _ref/blood. Idempotent; refuses anchors that drift from v0.0.19.

usage: python3 blood-staging-v0.0.19.py <private _ref/blood source tree>

Why the parked blood-staging-experiment.py still fell back `pending_decl` (cli/scripts/agent/ceil.sh cases 4/5):
1. `checkout_edit_try_bind` only called `admit_added` when `added.len() != 0`, and `added` holds ONLY paths of
   files absent from the prior layout (`prior is .None` in `checkout_edit`/`checkout_edit_with_disk`). A plain fn
   appended to an existing file has `added.len() == 0`, so `admit_added` never ran and `bind.has_pending()` was
   still true -> `QueryFallback.PendingDecl` (edit.blood:480-481 and :502-503 at v0.0.19).
2. `catalog_changed` was `kept is .Some && born_decls.len() != 0`. When born declarations live in an existing
   file (`kept is .None`), it stayed false, so `checkout_edit_finish` reused the old catalog digest/name table
   (`sites.reuse = .Some(...)`) and returned `registry = decls` WITHOUT `born_decls`. Making admission pass alone
   would have reused a name table missing the new declaration. Now `catalog_changed = born_decls.len() != 0`:
   `sites.reuse` stays `.None`, `decls` gets `born_decls` appended and name-sorted, and the caller packs a fresh
   catalog and computes `closed.runtime` via `qv2_runtime` over the complete `decls` (execute.blood:894, :1000).
3. Under `blood build` (`demand is .Image` for dev image cursors, execute.blood:463 and :569) a layout change
   returned early at edit.blood:299 (`LayoutChanged`) before admission was tried. The guard is lifted for
   `rule == .WhenClean` with `qv2_mounted_layout_ok(lib)`; `checkout_edit_finish` still enforces
   `qv2_mounted_delta_ok` and `qv2_born_fresh` and fails closed (`.None` -> unchanged full-stage fallback).
4. `checkout_admit_added` admitted only new files (`!added.contains(path)` -> `continue`) and all their items.
   Private helper `checkout_admit_added_ext(..., include_pending: bool)` keeps the legacy `include_pending=false`
   path byte-identical in behavior for `admit_added`/`checkout_bind_admit_added_indexed` and their tests, while
   `include_pending=true` also admits only plain fns/tests still present in `b.pending` (i.e. unmatched by the
   sealed catalog, so existing declarations are never re-minted) from edited files. New files still require
   every item to be `checkout_plain_item`. Admission runs on BOTH the indexed (`checkout_bind_indexed`) and
   streaming (`checkout_bind`) branches, which share `checkout_admit_added_ext`.

Expected win (honest bounds; compile in lead idle window, then verify with agent/ceil.sh):
- Incremental edits adding a plain fn in an existing file or a new plain-fn-only file avoid
  `fallback_full_stage` (~1.6 s CPU, stage +315 MB RSS) for that compile. Peak RSS is still set by emit
  (`emit_build_fn_shards`, compiler/emit/shard/plan.blood:268), so cold peak RSS barely moves (<= ~20 MB).
- First/cold builds still full-stage: generated workspaces add structs/impls/needs beyond plain fns, which
  `checkout_plain_item` deliberately refuses.
"""
import os
import sys

def edit(root, rel, pairs):
    p = os.path.join(root, rel)
    with open(p) as f:
        s = f.read()
    n = 0
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, "%s: anchor count %d != 1: %r" % (rel, s.count(old), old[:80])
        s = s.replace(old, new, 1)
        n += 1
    with open(p, "w") as f:
        f.write(s)
    print("%s: %d edit(s) applied (%s)" % (rel, n, "already patched" if n == 0 else "patched"))


root = sys.argv[1]

edit(root, "compiler/ingest/checkout.blood", [
    ("""priv fn checkout_admit_added(mut b: CheckoutBind, added: Set<str>, index: FrozenCheckoutIndex) -> Option<Map<Lineage, BindKey>> {
    let born = Map.new<Lineage, BindKey>()
    let any_ext = pkgs_any_external(b.names.pkgs)
    for i in 0..b.units.len() {
        let path = b.units[i].path
        if !added.contains(path) { continue }
        let .Some(s) = b.surfaces[i] else { return .None }
        let info = b.infos[i]
        if info.lin_count.to_u64() != s.items.len() || info.decls.len() != s.items.len() { return .None }
        for it in s.items { if !checkout_plain_item(it) { return .None } }""",
     """priv fn checkout_admit_added_ext(mut b: CheckoutBind, added: Set<str>, index: FrozenCheckoutIndex, include_pending: bool) -> Option<Map<Lineage, BindKey>> {
    let born = Map.new<Lineage, BindKey>()
    let any_ext = pkgs_any_external(b.names.pkgs)
    for i in 0..b.units.len() {
        let path = b.units[i].path
        let new_file = added.contains(path)
        if !new_file && (!include_pending || !b.edited.contains(path)) { continue }
        let .Some(s) = b.surfaces[i] else { return .None }
        let info = b.infos[i]
        if info.lin_count.to_u64() != s.items.len() || info.decls.len() != s.items.len() { return .None }
        if new_file { for it in s.items { if !checkout_plain_item(it) { return .None } } }"""),
    ("""        for j in 0..info.decls.len() {
            let d = info.decls[j]
            if is_spoofed_private_key(d.key, d.store_name) { return .None }""",
     """        for j in 0..info.decls.len() {
            let d = info.decls[j]
            if !new_file {
                if !b.pending.contains(d.store_name) { continue }
                if !checkout_plain_item(s.items[d.item_idx.to_u64()]) { return .None }
            }
            if is_spoofed_private_key(d.key, d.store_name) { return .None }"""),
    ("""/// Bind the declarations of files the sealed catalog never held, as a full stage would:
/// each key takes the lineage a cold bind mints first, and the binder sees it beside every
/// sealed name. Only files that declare plain functions and tests (no attribute, claim or
/// impl slot) qualify; the driver proves no other file can reach the new names. Returns
/// each admitted lineage with its key, or `.None` for a full stage.
pub fn CheckoutBind.admit_added(mut b: CheckoutBind, added: Set<str>) -> Option<Map<Lineage, BindKey>> {
    if b.mode != .Streaming { return .None }
    checkout_admit_added(mut b, added, frozen_checkout_index_empty())
}

/// Indexed counterpart of `admit_added` for a bind opened with `checkout_bind_indexed`.
pub fn checkout_bind_admit_added_indexed(mut b: CheckoutBind, added: Set<str>, index: FrozenCheckoutIndex) -> Option<Map<Lineage, BindKey>> {
    if b.mode != .Indexed || frozen_checkout_index_is_corrupt(index) { return .None }
    let res = checkout_admit_added(mut b, added, index)?
    if frozen_checkout_index_is_corrupt(index) { return .None }
    .Some(move res)
}""",
     """priv fn checkout_admit_added(mut b: CheckoutBind, added: Set<str>, index: FrozenCheckoutIndex) -> Option<Map<Lineage, BindKey>> {
    checkout_admit_added_ext(mut b, added, index, false)
}

/// Bind the declarations of files the sealed catalog never held, as a full stage would:
/// each key takes the lineage a cold bind mints first, and the binder sees it beside every
/// sealed name. Only files that declare plain functions and tests (no attribute, claim or
/// impl slot) qualify; the driver proves no other file can reach the new names. Returns
/// each admitted lineage with its key, or `.None` for a full stage.
pub fn CheckoutBind.admit_added(mut b: CheckoutBind, added: Set<str>) -> Option<Map<Lineage, BindKey>> {
    if b.mode != .Streaming { return .None }
    checkout_admit_added(mut b, added, frozen_checkout_index_empty())
}

/// Streaming bind admitting the plain functions/tests still unmatched in `pending` for every
/// path in `added`: new files in `added` qualify whole, existing edited files admit only
/// unmatched `checkout_plain_item` declarations (bloodstro-staging-v0.0.19).
pub fn CheckoutBind.admit_added_with_pending(mut b: CheckoutBind, added: Set<str>) -> Option<Map<Lineage, BindKey>> {
    if b.mode != .Streaming { return .None }
    checkout_admit_added_ext(mut b, added, frozen_checkout_index_empty(), true)
}

/// Indexed counterpart of `admit_added` for a bind opened with `checkout_bind_indexed`.
pub fn checkout_bind_admit_added_indexed(mut b: CheckoutBind, added: Set<str>, index: FrozenCheckoutIndex) -> Option<Map<Lineage, BindKey>> {
    if b.mode != .Indexed || frozen_checkout_index_is_corrupt(index) { return .None }
    let res = checkout_admit_added(mut b, added, index)?
    if frozen_checkout_index_is_corrupt(index) { return .None }
    .Some(move res)
}

/// Indexed counterpart of `admit_added_with_pending` for a bind opened with `checkout_bind_indexed`.
pub fn checkout_bind_admit_added_with_pending_indexed(mut b: CheckoutBind, added: Set<str>, index: FrozenCheckoutIndex) -> Option<Map<Lineage, BindKey>> {
    if b.mode != .Indexed || frozen_checkout_index_is_corrupt(index) { return .None }
    let res = checkout_admit_added_ext(mut b, added, index, true)?
    if frozen_checkout_index_is_corrupt(index) { return .None }
    .Some(move res)
}"""),
])

edit(root, "compiler/drive/session/edit.blood", [
    ("""    // so the caller must hand over every file's digest in case a complete restore is needed; an
    // image cursor keeps per-unit sources this path cannot extend.
    let kept: Option<Vec<Option<u64>>> = .None
    if state.observed.layout != now.layout || state.observed.files.len() != now.files.len() {
        fallback = blood.drive_core.QueryFallback.LayoutChanged
        if rule != blood.ingest.CommitRule.WhenClean || demand is .Image || !qv2_mounted_layout_ok(lib) { return .None }""",
     """    // so the caller must hand over every file's digest in case a complete restore is needed; an
    // image cursor refreshes per-unit sources from the edited and born bindings (bloodstro-staging-v0.0.19).
    let kept: Option<Vec<Option<u64>>> = .None
    if state.observed.layout != now.layout || state.observed.files.len() != now.files.len() {
        fallback = blood.drive_core.QueryFallback.LayoutChanged
        if rule != blood.ingest.CommitRule.WhenClean || !qv2_mounted_layout_ok(lib) { return .None }"""),
    ("""    let lazy_cache = Map.new<u64, V2Decl>()
    if has_frozen {
        let bind = blood.ingest.checkout_bind_indexed(delta_files, frozen_idx) ?? return .None
        if added.len() != 0 {
            born_keys = blood.ingest.checkout_bind_admit_added_indexed(mut bind, added, frozen_idx) ?? return .None
        }""",
     """    let lazy_cache = Map.new<u64, V2Decl>()
    // Candidate paths for born plain fns/tests: new files (`added`) plus edited files that may
    // declare new names. Only declarations still unmatched in `bind.pending` are admitted.
    let admit_paths = added.clone()
    for op in delta_files.ops {
        let .Upsert { unit } = op else { continue }
        let _ = admit_paths.insert_str_view(unit.path)
    }
    if has_frozen {
        let bind = blood.ingest.checkout_bind_indexed(delta_files, frozen_idx) ?? return .None
        if admit_paths.len() != 0 {
            born_keys = blood.ingest.checkout_bind_admit_added_with_pending_indexed(mut bind, admit_paths, frozen_idx) ?? return .None
        }"""),
    ("""        if added.len() != 0 {
            born_keys = bind.admit_added(added) ?? return .None
        }""",
     """        if admit_paths.len() != 0 {
            born_keys = bind.admit_added_with_pending(admit_paths) ?? return .None
        }"""),
    ("""        if !born_keys.contains(b.lineage) { continue }
        if !added.contains(b.path) { return .None }""",
     """        if !born_keys.contains(b.lineage) { continue }"""),
    ("""    let catalog_changed = kept is .Some && born_decls.len() != 0""",
     """    let catalog_changed = born_decls.len() != 0"""),
])
