"""v234 (VC1): the monthly device count.

At the first start-up of each calendar month (the device's own date) one extra picture is asked for with the path "monthly-user",
and the month is saved on the device once it has loaded. Every GoatCounter request is caught here; nothing really leaves."""
import datetime, os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v27 as s27   # the shared minifolio.app routing and counter helpers
from launch_helpers import app_ready, leave_launch

KEY = "shades-of-grey-counted-month"
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def saved(page):
    return page.evaluate("k => localStorage.getItem(k)", KEY)

def month_now(page):
    return page.evaluate("() => { const n = new Date(); return n.getFullYear() + '-' + String(n.getMonth() + 1).padStart(2, '0'); }")

def paths():
    return [s27.query_of(h["url"])["p"][0] for h in s27.counter["hits"]]

def start(page, url=s27.SITE):
    s27.counter["hits"].clear()
    page.goto(url)
    leave_launch(page)
    app_ready(page)
    page.wait_for_timeout(300)   # let the pictures arrive

def fresh(page, store=None, url=s27.SITE):
    """Fill the storage from a page with no script, then start the app once."""
    page.goto(s27.SITE_BASE + "privacy.html")
    page.evaluate("s => { localStorage.clear(); for (const [k, v] of Object.entries(s)) localStorage.setItem(k, v); }", store or {})
    start(page, url)

def new_page(browser, **options):
    context = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce", **options)
    context.route(s27.SITE_BASE + "**", s27.serve_site)
    context.route("https://dim3ry.goatcounter.com/**", s27.counter_route)
    return context.new_page()

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = new_page(browser)

        fresh(page)
        monthly = [h for h in s27.counter["hits"] if "monthly-user" in h["url"]]
        check("the first start in a month sends the visit and the monthly picture", paths() == ["/", "monthly-user"], paths())
        q = s27.query_of(monthly[0]["url"]) if monthly else {}
        check("the monthly one carries only the path and a cache-buster, with no referrer", sorted(q) == ["p", "rnd"] and not monthly[0]["referer"], q)
        check("the month is saved once it has loaded", saved(page) == month_now(page), saved(page))
        check("backups leave it out", page.evaluate("([k, m]) => { const t = JSON.stringify(backupData()); return !t.includes(k) && !t.includes('\"' + m + '\"'); }", [KEY, saved(page)]))
        page.evaluate("() => { render(); countThisVisit(); }")
        page.wait_for_timeout(200)
        check("a redraw or a second call sends nothing more", len(s27.counter["hits"]) == 2, paths())
        start(page)
        check("the second start in the month sends only the visit", paths() == ["/"], paths())

        fresh(page, url=s27.SITE + "?from=club")
        qs = [s27.query_of(h["url"]) for h in s27.counter["hits"]]
        check("a link tag goes with the visit and not with the monthly picture", len(qs) == 2 and "q" in qs[0] and "q" not in qs[1], qs)

        for label, value in [("last month or older", "2020-01"), ("an odd value", "yes"), ("empty", "")]:
            fresh(page, {KEY: value})
            check(f"a saved value that is {label} counts again", paths() == ["/", "monthly-user"] and saved(page) == month_now(page), (paths(), saved(page)))

        for mode in ["abort", "500"]:
            s27.counter["mode"] = mode
            fresh(page)
            check(f"[{mode}] a failed request saves nothing", "monthly-user" in paths() and saved(page) is None, (paths(), saved(page)))
            s27.counter["mode"] = "ok"
            start(page)
            check(f"[{mode}] the next start tries again", "monthly-user" in paths() and saved(page) == month_now(page), (paths(), saved(page)))

        fresh(page, {"shades-of-grey-settings": '{"countVisits": false}'})
        check("with Counting visits off, nothing is sent and nothing is saved", paths() == [] and saved(page) is None, (paths(), saved(page)))

        fresh(page)
        s27.counter["hits"].clear()
        page.goto(s27.URL)
        page.evaluate("() => localStorage.clear()")
        start(page, s27.URL)
        check("another address (localhost) sends and saves nothing", paths() == [] and saved(page) is None, (paths(), saved(page)))

        # 23:30 UTC on 31 January is already February in Auckland
        east = new_page(browser, timezone_id="Pacific/Auckland")
        east.clock.set_system_time(datetime.datetime(2027, 1, 31, 23, 30, tzinfo=datetime.timezone.utc))
        fresh(east, {KEY: "2027-01"})
        check("the month is the device's local date, not UTC", paths() == ["/", "monthly-user"] and saved(east) == "2027-02", (paths(), saved(east)))
        browser.close()

    print(f"\n{results.count(True)} passed, {results.count(False)} failed")
    sys.exit(1 if False in results else 0)

if __name__ == "__main__":
    main()
