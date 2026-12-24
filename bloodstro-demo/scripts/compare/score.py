#!/usr/bin/env python3
"""The referee: every row of SCOREBOARD.md with the Astro value, the Bloodstro value, the winner, and the date and commit of the
measurement, built only from measured data:
  * the /compare snapshot (src/data/compare/manifest.json + weight.json): shipped script, requests, CSS, HTML, static folder,
  * the benchmark: bench/results/final.json (the lead's final run) when it exists at git HEAD, else the earlier per-site runs
    bench/results/{astro,bloodstro}-{static,ssr}.json (also at HEAD),
  * bloodstro-demo/src/data/parity.json (demo checks) and PARITY_PLAN.md (feature rows), both at git HEAD.
A row without a measurement says "not measured"; nothing is typed by hand. Writes score.json into each given compare data dir
and, with --lead, /home/ubuntu/dev/_work/score.json.
usage: score.py --data DIR [--out DIR ...] [--lead]   (DIR holds manifest.json and weight.json; default out = DIR)"""
import argparse, json, os, re, statistics, subprocess, sys
from pathlib import Path

# the repo (a copy of this script in an exported tree, e.g. demo_compare's workspace, still reads git from the repo)
DEV = Path(__file__).resolve().parents[3]
if not (DEV / ".git").exists():
    DEV = Path(os.environ.get("BS_DEV", "/home/ubuntu/dev"))


def git(*a):
    r = subprocess.run(["git", "-C", str(DEV)] + list(a), capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def head_json(path):
    t = git("show", "HEAD:" + path)
    try:
        return json.loads(t) if t else None
    except ValueError:
        return None


def last_commit(path):
    t = git("log", "-1", "--format=%h %cI", "HEAD", "--", path)
    return tuple(t.split()) if t else ("", "")


def get(x, *path):
    for k in path:
        if not isinstance(x, dict) or k not in x:
            return None
        x = x[k]
    return x


def median(v):
    v = [x for x in (v or []) if isinstance(x, (int, float))]
    return statistics.median(v) if v else None


def kb(n):
    return "%.1f KB" % (n / 1000)


def fmt(v, unit):
    if v is None:
        return "not measured"
    if unit == "KB":
        return kb(v)
    if unit == "MB":
        return "%.1f MB" % v if v < 100 else "%.0f MB" % v
    if unit == "s":
        return "%.3f s" % v if v < 0.1 else "%.2f s" % v
    if unit == "ms":
        return "%.1f ms" % v
    if unit == "req/s":
        return "{:,.0f} req/s".format(v)
    return "%s %s" % (v, unit) if unit else str(v)


# ---------------------------------------------------------------- benchmark sources
def bench_source():
    """(kind, data, date, commit): the final run if committed, else the earlier per-site runs."""
    f = head_json("bench/results/final.json")
    if f:
        m = f.get("machine", {})
        return "final", f, m.get("date_utc") or last_commit("bench/results/final.json")[1], m.get("bloodstro_git") or last_commit("bench/results/final.json")[0]
    runs = {k: head_json("bench/results/%s.json" % k) for k in ("astro-static", "astro-ssr", "bloodstro-static", "bloodstro-ssr")}
    if not all(runs.values()):
        return None, None, "", ""
    date = max(get(r, "machine", "date_utc") or "" for r in runs.values())
    return "runs", runs, date, ""


def bench_values(kind, d):
    """{row: (astro, bloodstro)} from either source. A value that is not in the data is None."""
    out = {}
    if kind == "runs":
        A, B = d["astro-ssr"], d["bloodstro-ssr"]
        As, Bs = d["astro-static"], d["bloodstro-static"]
        srv = ("serve", "server")
        out["rps"] = (get(A, *srv, "load", "/", "rps"), get(B, *srv, "load", "/", "rps"))
        out["p99"] = (get(A, *srv, "load", "/", "latency_ms", "99"), get(B, *srv, "load", "/", "latency_ms", "99"))
        out["rss_idle"] = (get(A, *srv, "rss_mb_after_idle_start"), get(B, *srv, "rss_mb_after_idle_start"))
        out["rss_load"] = (get(A, *srv, "load", "/", "rss_peak_mb_during_load"), get(B, *srv, "load", "/", "rss_peak_mb_during_load"))
        out["start"] = (get(A, *srv, "start_to_ready_s"), get(B, *srv, "start_to_ready_s"))
        out["deploy_bytes"] = (get(A, "size", "deploy_bytes"), get(B, "size", "deploy_bytes"))
        out["deploy_files"] = (get(A, "size", "deploy_files"), get(B, "size", "deploy_files"))
        out["cold"] = (get(As, "build", "cold", "median_s"), get(Bs, "build", "cold", "median_s"))
        ka, kb_ = get(As, "build", "cold_peak_rss_kb"), get(Bs, "build", "cold_peak_rss_kb")
        out["cold_rss"] = (ka / 1024 if ka else None, kb_ / 1024 if kb_ else None)
        out["edit"] = (get(As, "build", "rebuild_one_post_edit", "median_s"), get(Bs, "build", "rebuild_one_post_edit", "median_s"))
        out["dev_start"] = (median(get(As, "dev", "start_to_first_200_s")), median(get(Bs, "dev", "start_to_first_200_s")))
        out["dev_edit"] = (median(get(As, "dev", "edit_to_visible_s")), median(get(Bs, "dev", "edit_to_visible_s")))
        out["lh_perf"] = (get(A, *srv, "lighthouse", "pages", "/", "score"), get(B, *srv, "lighthouse", "pages", "/", "score"))
        out["lh_note"] = "Lighthouse performance of / on the server build only (mobile preset); accessibility, best practices and SEO not measured"
        return out
    # final.json: the paths export.py reads (bench/export.py), per site under "sites"
    S = d.get("sites", {})
    SSR = ("ssr", "variants", "ssr-3cores")
    W = SSR + ("load", "single:/", "wrk")

    def both(*p):
        return get(S.get("astro"), *p), get(S.get("bloodstro"), *p)

    def med_of(*p):
        a, b = both(*p)
        f = lambda x: x.get("median") if isinstance(x, dict) else x
        return f(a), f(b)
    out["rps"] = med_of(*W, "rps")
    out["p99"] = med_of(*W, "p99_ms")
    out["rss_idle"] = both(*SSR, "rss_idle_mb")
    out["rss_load"] = med_of(*W, "rss_peak_mb")
    out["start"] = both(*SSR, "start_to_ready_s")
    out["deploy_bytes"] = both("ssr", "size", "bytes")
    out["deploy_files"] = both("ssr", "size", "files")
    out["cold"] = med_of("build", "static", "cold", "s")
    out["cold_rss"] = med_of("build", "static", "cold", "peak_rss_mb")
    out["edit"] = med_of("build", "static", "edit_one_post", "s")
    out["dev_start"] = med_of("dev", "start_to_first_200_s")
    out["dev_edit"] = med_of("dev", "edit_to_visible_s")
    out["lh_perf"] = med_of("lighthouse", "/", "performance")
    out["lh_note"] = "Lighthouse from the final run"
    return out


# ---------------------------------------------------------------- winner rules
def pick(a, b, better):
    """'bloodstro' | 'astro' | 'tie' | 'none' for one value pair."""
    if a is None or b is None:
        return "none"
    if a == b:
        return "tie"
    return "bloodstro" if (b < a) == (better == "lower") else "astro"


def combine(ws):
    ws = [w for w in ws]
    if not ws or "none" in ws:
        return "none"
    if all(w == "bloodstro" for w in ws):
        return "bloodstro"
    if all(w in ("astro", "tie") for w in ws) and "astro" in ws:
        return "astro"
    if all(w == "tie" for w in ws):
        return "tie"
    return "split"


STAMP = {"bloodstro": "Bloodstro wins", "astro": "Astro wins", "tie": "tie", "split": "split", "none": "not measured", "open": "not yet"}


def scoreboard_rows():
    """(n, metric, target, owner) for every row of SCOREBOARD.md at HEAD."""
    t = git("show", "HEAD:SCOREBOARD.md") or ""
    rows = []
    for line in t.splitlines():
        m = re.match(r"\|\s*(\d+)\s*\|(.*)\|$", line)
        if m:
            c = [x.strip() for x in m.group(2).split("|")]
            rows.append((int(m.group(1)), c[0], c[3] if len(c) > 3 else "", c[4] if len(c) > 4 else ""))
    return rows


def build(data):
    man = json.loads((data / "manifest.json").read_text())
    wt = json.loads((data / "weight.json").read_text())
    W = man.get("weights") or {}
    wc, wd = man.get("weights_commit", ""), man.get("weights_date", "")
    rows_w = wt.get("rows", [])
    kind, bd, bdate, bcommit = bench_source()
    bv = bench_values(kind, bd) if kind else {}
    bsrc = "bench/results/final.json (final run)" if kind == "final" else "bench/results/*-{static,ssr}.json (earlier run, before the final idle-machine run)"
    par = head_json("bloodstro-demo/src/data/parity.json") or {}
    pc, pd = last_commit("PARITY_PLAN.md")
    plan = git("show", "HEAD:PARITY_PLAN.md") or ""
    R = {}

    def put(n, astro, bs, winner, date, commit, source, note=""):
        R[n] = dict(astro=astro, bloodstro=bs, winner=winner, stamp=STAMP[winner], date=date, commit=commit, source=source, note=note)

    def bench_row(n, keys, units, better, labels=None, note=""):
        pairs = [bv.get(k, (None, None)) for k in keys]
        sa = " / ".join(fmt(p[0], u) for p, u in zip(pairs, units))
        sb = " / ".join(fmt(p[1], u) for p, u in zip(pairs, units))
        put(n, sa, sb, combine([pick(p[0], p[1], better) for p in pairs]) if kind else "none", bdate, bcommit or "not recorded by this run", bsrc, note)

    bench_row(1, ["rps"], ["req/s"], "higher", note="SSR of / under wrk, 64 connections")
    bench_row(2, ["p99"], ["ms"], "lower")
    put(3, "not measured", "not measured", "none", "", "", "", "both static builds are served by the same nginx in the benchmark; Bloodstro's own static server is not measured")
    bench_row(4, ["rss_idle", "rss_load"], ["MB", "MB"], "lower", note="idle / peak under load")
    bench_row(5, ["start"], ["s"], "lower")
    if kind:
        by, fi = bv.get("deploy_bytes", (None, None)), bv.get("deploy_files", (None, None))
        mb = lambda v: v / 1048576 if v else None
        put(6, "%s in %s files" % (fmt(mb(by[0]), "MB"), fi[0]), "%s in %s files" % (fmt(mb(by[1]), "MB"), fi[1]),
            combine([pick(by[0], by[1], "lower"), pick(fi[0], fi[1], "lower")]), bdate, bcommit or "not recorded by this run", bsrc,
            "server deploy folder: bytes and files")
    else:
        put(6, "not measured", "not measured", "none", "", "", "")

    # shipped weight: from the /compare snapshot (built at weights_commit)
    if rows_w:
        def med(f):
            return statistics.median([f(r) for r in rows_w])
        home = next((r for r in rows_w if r["route"] == "/"), None)
        sa = [med(lambda r: r["astro_script"]["br"]), home["astro_script"]["br"] if home else None, sum(r["astro_script"]["br"] for r in rows_w)]
        sb = [med(lambda r: r["bs_script"]["br"]), home["bs_script"]["br"] if home else None, sum(r["bs_script"]["br"] for r in rows_w)]
        every = all(r["bs_script"]["br"] < r["astro_script"]["br"] for r in rows_w)
        worse = all(r["bs_script"]["br"] >= r["astro_script"]["br"] for r in rows_w)
        src = "src/data/compare/weight.json (static builds of both twins, %d pages)" % len(rows_w)
        put(7, " / ".join(kb(x) for x in sa), " / ".join(kb(x) for x in sb), "bloodstro" if every else ("astro" if worse else "split"), wd, wc, src,
            "typical (median page) / home / all pages; JS + wasm + inline scripts, brotli; Bloodstro more on %d of %d pages" % (
                sum(1 for r in rows_w if r["bs_script"]["br"] > r["astro_script"]["br"]), len(rows_w)))
        ra = [med(lambda r: r["astro"]["requests"]), sum(r["astro"]["requests"] for r in rows_w)]
        rb = [med(lambda r: r["bs"]["requests"]), sum(r["bs"]["requests"] for r in rows_w)]
        every = all(r["bs"]["requests"] < r["astro"]["requests"] for r in rows_w)
        worse = all(r["bs"]["requests"] >= r["astro"]["requests"] for r in rows_w)
        put(8, "%g / %d" % tuple(ra), "%g / %d" % tuple(rb), "bloodstro" if every else ("astro" if worse else "split"), wd, wc, src, "median page / all pages")
        ca, cb = med(lambda r: r["astro"]["css"]["br"]), med(lambda r: r["bs"]["css"]["br"])
        exact = lambda v: "%s (%s B)" % (kb(v), "{:,.0f}".format(v))
        put(9, exact(ca), exact(cb), pick(ca, cb, "lower"), wd, wc, src, "median page, brotli")
        ha, hb = med(lambda r: r["astro"]["html"]["br"]), med(lambda r: r["bs"]["html"]["br"])
        put(10, exact(ha), exact(hb), pick(ha, hb, "lower"), wd, wc, src, "median page, brotli")
    else:
        for n in (7, 8, 9, 10):
            put(n, "not measured", "not measured", "none", "", "", "")
    dist = W.get("dist")
    if dist:
        a, b = dist["astro"], dist["bs"]
        put(11, "%s, %d files" % (kb(a["bytes"]), a["files"]), "%s, %d files (%s without .br/.gz copies)" % (kb(b["bytes"]), b["files"], kb(b["bytes_no_precompressed"])),
            pick(a["bytes"], b["bytes"], "lower"), wd, wc, "the measured dist folders (manifest weights.dist)", "whole static output folder, bytes on disk")
    else:
        put(11, "not measured", "not measured", "none", "", "", "")
    bench_row(12, ["cold"], ["s"], "lower", note="static build, median")
    bench_row(13, ["cold_rss"], ["MB"], "lower")
    bench_row(14, ["edit"], ["s"], "lower", note="rebuild after one post edit, median")
    bench_row(15, ["dev_start", "dev_edit"], ["s", "s"], "lower", note="dev server start to first 200 / edit to visible, median of runs")
    bench_row(16, ["lh_perf"], [""], "higher", note=bv.get("lh_note", ""))
    if R[16]["winner"] == "tie":
        R[16]["note"] += "; equal scores"

    # parity rows: Astro is the definition, so the row is won only when complete
    marks = re.findall(r"^\s*- \[([x~ ])\]", plan, re.M)
    x, t, o = marks.count("x"), marks.count("~"), marks.count(" ")
    put(17, "definition", "%d ticked / %d [~] / %d open of %d" % (x, t, o, len(marks)), "tie" if marks and x == len(marks) else "open", pd, pc, "PARITY_PLAN.md at HEAD",
        "checkbox lines `- [x]`, `- [~]`, `- [ ]`")
    if par:
        put(18, "definition", "%d/%d checks, %d/%d rows green" % (par.get("passed", 0), par.get("total", 0), par.get("green", 0), len(par.get("pages", []))),
            "tie" if par.get("passed") == par.get("total") and par.get("green") == len(par.get("pages", [])) else "open",
            par.get("generated", ""), par.get("framework", ""), "bloodstro-demo/src/data/parity.json at HEAD")
    else:
        put(18, "not measured", "not measured", "none", "", "", "")
    put(19, "definition", "not measured", "none", "", "", "", "_work/integrations-audit.md is a read-only audit, not a measurement")

    out = []
    for n, metric, target, owner in scoreboard_rows():
        r = R.get(n) or dict(astro="not measured", bloodstro="not measured", winner="none", stamp=STAMP["none"], date="", commit="", source="", note="")
        out.append(dict(n=n, metric=metric, target=target, owner=owner, **r))
    wins = {k: sum(1 for r in out if r["winner"] == k) for k in STAMP}
    return dict(rows=out, counts=wins, total=len(out),
                sources=dict(weights=dict(commit=wc, date=wd), bench=dict(kind=kind or "none", date=bdate, commit=bcommit), parity=dict(date=par.get("generated", ""), commit=par.get("framework", ""))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", action="append")
    ap.add_argument("--lead", action="store_true")
    a = ap.parse_args()
    data = Path(a.data)
    s = build(data)
    text = json.dumps(s, indent=1) + "\n"
    for o in (a.out or [str(data)]):
        Path(o).mkdir(parents=True, exist_ok=True)
        (Path(o) / "score.json").write_text(text)
    if a.lead:
        (DEV / "_work").mkdir(exist_ok=True)
        (DEV / "_work/score.json").write_text(text)
    print("score: %d rows, %s" % (s["total"], ", ".join("%s %d" % (k, v) for k, v in s["counts"].items() if v)))


if __name__ == "__main__":
    main()
