#!/usr/bin/env python3
"""Unit test of score.py's best-Astro selection on a final.json-shaped fixture (no files read). usage: python3 score_test.py"""
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("score", pathlib.Path(__file__).with_name("score.py"))
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)


def ssr(rps, p99, rss=100, ready=0.2):
    return {"ssr": {"variants": {"ssr-3cores": {"start_to_ready_s": ready, "rss_idle_mb": rss,
                                                "load": {"single:/": {"wrk": {"rps": {"median": rps}, "p99_ms": {"median": p99}, "rss_peak_mb": {"median": rss * 2}}}}}},
                    "size": {"bytes": 1000, "files": 10}},
            "build": {"static": {"cold": {"s": {"median": 3.0}, "peak_rss_mb": {"median": 400}}, "edit_one_post": {"s": {"median": 2.0}}}}}


final = {"sites": {"astro": ssr(1200, 160), "astro-bun": ssr(4000, 40, ready=0.05), "bloodstro": ssr(30000, 4, rss=6, ready=0.01)}}
v = score.bench_values("final", final)
fails = []
def eq(name, got, want):
    if got != want:
        fails.append("%s: got %r want %r" % (name, got, want))
eq("best rps is Bun", v["rps"]["astro"], (4000, "astro-bun:ssr-3cores"))
eq("node rps kept", v["rps"]["node"], (1200, "astro:ssr-3cores"))
eq("best p99 is Bun (lower)", v["p99"]["astro"], (40, "astro-bun:ssr-3cores"))
eq("bloodstro rps", v["rps"]["bs"], (30000, "bloodstro:ssr-3cores"))
eq("start best", v["start"]["astro"][0], 0.05)
eq("build candidates", v["cold"]["node"], (3.0, "astro:build"))
final["best_astro"] = {"rps": {"value": {"median": 5000}, "variant": "astro-bun-compile:ssr"}}
eq("explicit best_astro wins", score.bench_values("final", final)["rps"]["astro"], (5000, "astro-bun-compile:ssr"))
eq("pick higher", score.pick(4000, 30000, "higher"), "bloodstro")
eq("pick lower", score.pick(40, 4, "lower"), "bloodstro")
eq("combine split", score.combine(["bloodstro", "astro"]), "split")
print("\n".join(fails) or "score_test: 11/11 ok")
sys.exit(1 if fails else 0)
