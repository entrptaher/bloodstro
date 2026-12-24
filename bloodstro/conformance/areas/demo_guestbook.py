"""Demo: `/guestbook` over the local database (db round 5: db/config.blood + db/seed.blood, `bloodstro build` prepares
.bloodstro/content.db, bloodstro.db queries with bound parameters). Server build only. Astro 7 has no database (it removed
@astrojs/db), so there is no twin: the checks are the plan's behavior (a post is stored and still there on the next request),
over HTTP; the Chromium post-and-reload check runs in the visual phase."""
import json, os, re, subprocess
from lib import *
import _demo
from demo_cookies import SsrDemo

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "..", "islands", ".venv", "bin", "python")
DOC = "docs.astro.build (Astro DB, @astrojs/db 0.21.3: seed + insert from a form)"


def entries(h):
    return re.findall(r'<li><strong>([^<]*)</strong> <span>([^<]*)</span></li>', h)


def suites():
    s = SsrDemo()
    su = Suite(s, "demo_guestbook", "bloodstro-demo/ondemand/pages/guestbook.bstro, ondemand/db, bloodstro/db")

    def post(site, body):
        return site.req("/guestbook", method="POST", data=body, headers={"Content-Type": "application/x-www-form-urlencoded",
                        "Origin": "http://localhost:%d" % site.port, "Sec-Fetch-Site": "same-origin"})

    def seed(site):
        r = site.get("/guestbook")
        e = entries(r.text)
        return r.status == 200 and e[-2:] == [("Oskar", "Built once, served from SQLite."), ("Mara", "First drop in the book.")], "status %d %r" % (r.status, e)
    su.t("the seeded entries are listed, newest first", DOC, "Oskar, then Mara (seed order reversed)", seed)

    def sign(site):
        before = len(entries(site.get("/guestbook").text))
        r = post(site, "author=Ada&message=Signed+over+HTTP")
        after = entries(site.get("/guestbook").text)
        return (r.status == 303 and r.h("location").endswith("/guestbook") and len(after) == before + 1
                and after[0] == ("Ada", "Signed over HTTP")), "post %d %r; %d -> %d, first %r" % (r.status, r.h("location"), before, len(after), after[:1])
    su.t("a valid post inserts a row and redirects back (303); the next request shows it first", DOC, "303, one more entry, newest first", sign)

    def invalid(site):
        before = len(entries(site.get("/guestbook").text))
        r = post(site, "author=A&message=hi")
        after = len(entries(site.get("/guestbook").text))
        return r.status == 400 and "Your name needs at least 2 characters." in r.text and after == before, "post %d, %d -> %d" % (r.status, before, after)
    su.t("an invalid post answers 400 with the problem and stores nothing", DOC, "400, same count", invalid)

    def injection(site):
        evil = "x'); DROP TABLE Entry; --"
        r = post(site, "author=" + subprocess.run(["python3", "-c", "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1]))", evil], capture_output=True, text=True).stdout.strip() + "&message=still+here")
        e = entries(site.get("/guestbook").text)
        import html
        return r.status == 303 and e and html.unescape(e[0][0]) == evil and len(e) >= 3, "post %d, first %r, %d entries" % (r.status, e[:1], len(e))
    su.t("bound parameters: an SQL-looking name is stored as text and the table stays", DOC, "stored literally", injection)

    def browser(site):
        code = ("import json,sys\nfrom playwright.sync_api import sync_playwright\nwith sync_playwright() as p:\n b=p.chromium.launch(args=['--no-sandbox']);pg=b.new_page()\n"
                " pg.goto(sys.argv[1]+'/guestbook');pg.fill('[name=author]','Browser');pg.fill('[name=message]','Posted in Chromium')\n"
                " pg.click('button[type=submit]');pg.wait_for_load_state();pg.reload()\n"
                " print(json.dumps({'first':pg.inner_text('.book li >> nth=0')}))\n b.close()\n")
        r = subprocess.run([PY, "-c", code, site.url], capture_output=True, text=True, timeout=120)
        v = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"fail": (r.stderr or r.stdout)[-300:]}
        return "Browser" in v.get("first", "") and "Posted in Chromium" in v.get("first", ""), json.dumps(v)
    _demo.browser_t(su, "Chromium posts a message and sees it after a reload", DOC, "the new entry first", browser)
    return [su]


if __name__ == "__main__":
    import sys
    for x in suites():
        x.run()
    sys.exit(0 if all(r["ok"] for r in RESULTS) else 1)
