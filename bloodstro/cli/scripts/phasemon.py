#!/usr/bin/env python3
"""Per-phase CPU and RSS of a build command (docs/PARITY_PLAN.md row 131, cli/BUILD_PHASES.md).

usage: phasemon.py --kind bloodstro|astro --out <json> [--interval 0.02] -- <command...>

Runs the command, samples its whole process tree every `interval` seconds from /proc (CPU = utime+stime+cutime+cstime
of every live process in the tree, so a reaped child's time stays counted through its parent; RSS = the largest single
process and the sum over the tree) and reads the command's stderr+stdout line by line. A line that ends a phase splits
the run: Bloodstro prints `  [phase] <name>  N ms` at the end of each phase (BLOODSTRO_TIMING=1 or --timings, see
cli/src/build.blood phase_time); Astro 7.5.3 prints its own step lines (`[build] Collecting build info...`, `[vite] ✓ built
in`, `generating static routes`, `✓ Completed in`, `[build] Complete!`), mapped by ASTRO_MARKS below. Each phase gets its
wall time (from the previous boundary), CPU seconds used in it, the peak RSS of the largest process and of the tree.
Phases that overlap in Bloodstro (islands compile in the background while the site compiles) are attributed to the
phase that is current in the CLI's log, which is what a user waits for.
Output JSON: {"kind", "cmd", "exit", "wall_s", "cpu_s", "peak_rss_mb", "peak_tree_rss_mb", "phases": [{"name", "wall_s",
"cpu_s", "peak_rss_mb", "peak_tree_rss_mb"}]}. Phase CPU sums to the total CPU and phase walls to the total wall."""
import json, os, re, subprocess, sys, threading, time

CLK = os.sysconf("SC_CLK_TCK")
PAGE = os.sysconf("SC_PAGE_SIZE")

# Astro 7.5.3 build log (core/build/index.js, static-build.js, generate.js), in order: the line that ENDS each phase and
# the phase's name. Matching moves forward only (`✓ Completed in` appears several times); optional steps may be absent.
ASTRO_MARKS = [
    (re.compile(r"\[types\] Generated"), "config + content sync + types"),
    (re.compile(r"\[build\] .*Completed in"), "collect build info"),
    (re.compile(r"generating static routes"), "vite server + client bundles"),
    (re.compile(r"^(?!.*\[build\]).*✓ Completed in"), "prerender pages"),
    (re.compile(r"generating optimized images"), "prerender pages"),
    (re.compile(r"^(?!.*\[build\]).*✓ Completed in"), "optimize images"),
    (re.compile(r"\[build\] .*Completed in"), "finish static build"),
    (re.compile(r"\[build\] .* page\(s\) built in"), "integrations build:done (sitemap)"),
    (re.compile(r"\[build\] Complete!"), "finish"),
]


def astro_mark(line, pos):
    """(phase name, next position) when `line` is one of ASTRO_MARKS at or after `pos`, else (None, pos)."""
    for i in range(pos, len(ASTRO_MARKS)):
        rx, name = ASTRO_MARKS[i]
        if rx.search(line):
            return name, i + 1
    return None, pos


BS_MARK = re.compile(r"^\s*\[phase\] (.+?)  (\d+) ms\s*$")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def tree(root):
    """pid -> children map of the whole system, then the descendants of root (root included)."""
    kids = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % d) as f:
                st = f.read()
        except OSError:
            continue
        ppid = int(st[st.rfind(")") + 2:].split()[1])
        kids.setdefault(ppid, []).append(int(d))
    out, todo = [], [root]
    while todo:
        p = todo.pop()
        out.append(p)
        todo.extend(kids.get(p, []))
    return out


def sample(root):
    """(cpu seconds of the tree, largest RSS bytes, tree RSS bytes)."""
    cpu = big = tot = 0
    for p in tree(root):
        try:
            with open("/proc/%d/stat" % p) as f:
                st = f.read()
        except OSError:
            continue
        a = st[st.rfind(")") + 2:].split()
        # fields after ")": state(0) ppid(1) ... utime(11) stime(12) cutime(13) cstime(14) ... rss(21)
        cpu += int(a[11]) + int(a[12]) + int(a[13]) + int(a[14])
        r = int(a[21]) * PAGE
        tot += r
        big = max(big, r)
    return cpu / CLK, big, tot


def main():
    args = sys.argv[1:]
    kind, out, interval = "bloodstro", None, 0.02
    while args and args[0] != "--":
        if args[0] == "--kind":
            kind = args[1]; args = args[2:]
        elif args[0] == "--out":
            out = args[1]; args = args[2:]
        elif args[0] == "--interval":
            interval = float(args[1]); args = args[2:]
        else:
            sys.exit("phasemon: unknown option %s" % args[0])
    cmd = args[1:]
    if not cmd:
        sys.exit(__doc__)
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    lock = threading.Lock()
    state = {"cpu": 0.0, "big": 0, "tot": 0, "pbig": 0, "ptot": 0}
    marks = []  # (t, name, cpu at the mark, peak big, peak tot)
    stop = threading.Event()

    def poll():
        while not stop.is_set():
            c, b, t = sample(p.pid)
            with lock:
                state["cpu"] = max(state["cpu"], c)
                state["pbig"] = max(state["pbig"], b)
                state["ptot"] = max(state["ptot"], t)
                state["big"] = max(state["big"], b)
                state["tot"] = max(state["tot"], t)
            stop.wait(interval)

    th = threading.Thread(target=poll, daemon=True)
    th.start()
    log = []
    apos = 0
    for line in p.stdout:
        line = ANSI.sub("", line.rstrip("\n"))
        log.append(line)
        name = None
        if kind == "bloodstro":
            m = BS_MARK.match(line)
            if m:
                name = m.group(1)
        else:
            name, apos = astro_mark(line, apos)
        if name:
            c, b, t = sample(p.pid)
            with lock:
                state["cpu"] = max(state["cpu"], c)
                pb, pt = max(state["pbig"], b), max(state["ptot"], t)
                marks.append((time.monotonic() - t0, name, state["cpu"], pb, pt))
                state["pbig"], state["ptot"] = b, t
    rc = p.wait()
    stop.set()
    th.join()
    # the exited command: its own rusage is the exact total CPU and the exact peak of its largest process
    wall = time.monotonic() - t0
    try:
        import resource
        r = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu_total = r.ru_utime + r.ru_stime
        peak_rss = r.ru_maxrss * 1024
    except Exception:
        cpu_total, peak_rss = state["cpu"], state["big"]
    cpu_total = max(cpu_total, state["cpu"])
    peak_rss = max(peak_rss, state["big"])
    phases, prev_t, prev_cpu = [], 0.0, 0.0
    for (t, name, c, pb, pt) in marks:
        if phases and phases[-1]["name"] == name:   # repeated marker (Astro prints "built in" per bundle): one phase
            ph = phases[-1]
            ph["wall_s"] += t - prev_t
            ph["cpu_s"] += c - prev_cpu
            ph["peak_rss_mb"] = max(ph["peak_rss_mb"], pb >> 20)
            ph["peak_tree_rss_mb"] = max(ph["peak_tree_rss_mb"], pt >> 20)
        else:
            phases.append(dict(name=name, wall_s=t - prev_t, cpu_s=c - prev_cpu, peak_rss_mb=pb >> 20, peak_tree_rss_mb=pt >> 20))
        prev_t, prev_cpu = t, c
    with lock:
        tail_big, tail_tot = state["pbig"], state["ptot"]
    phases.append(dict(name="rest (after the last phase line)", wall_s=wall - prev_t, cpu_s=cpu_total - prev_cpu,
                       peak_rss_mb=tail_big >> 20, peak_tree_rss_mb=tail_tot >> 20))
    for ph in phases:
        ph["wall_s"] = round(ph["wall_s"], 3)
        ph["cpu_s"] = round(max(ph["cpu_s"], 0.0), 3)
    res = dict(kind=kind, cmd=cmd, exit=rc, wall_s=round(wall, 3), cpu_s=round(cpu_total, 3), peak_rss_mb=peak_rss >> 20,
               peak_tree_rss_mb=state["tot"] >> 20, phases=phases, log_tail=log[-15:])
    s = json.dumps(res, indent=1)
    if out:
        with open(out, "w") as f:
            f.write(s + "\n")
    else:
        print(s)
    sys.exit(rc)


if __name__ == "__main__":
    main()
