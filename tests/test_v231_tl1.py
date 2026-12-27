"""TL1 (v231): the Progress timeline's dates sit on calendar boundaries and the axis covers the whole chosen period. New behaviour only.
Serve the repo first (run_all.py does), then: python3 tests/test_v231_tl1.py"""
import json, os, sys
from datetime import date, datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from launch_helpers import leave_launch

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
TODAY = date(2026, 12, 9)   # a Wednesday
failed, errors = [], []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

def load(b, days_ago, width=390):
    first = (TODAY - timedelta(days=days_ago)).isoformat()
    unit = {"id": 1, "name": "Unit", "hobby": "", "faction": "", "stage": 1, "count": 5, "added": first, "log": [[first, 1]]}
    page = b.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce", service_workers="block", timezone_id="Europe/London")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.clock.set_system_time(datetime(TODAY.year, TODAY.month, TODAY.day, 12, tzinfo=timezone.utc))
    page.goto(BASE + "/manifest.json")
    page.evaluate("(u) => { localStorage.clear(); localStorage.setItem('mini-tracker-models', u); localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'dashboard' })); }", json.dumps([unit]))
    page.goto(BASE + "/index.html")
    page.wait_for_function("() => window.minifolioStarted === true")
    leave_launch(page)
    page.wait_for_selector("#history-chart svg")
    return page

READ = r"""() => {
    const svg = document.querySelector('#history-chart svg');
    const dates = [...svg.querySelectorAll('text')].filter(t => t.getAttribute('y') == svg.getAttribute('height') - 8)
        .map(t => { const b = t.getBBox(); return { text: t.textContent, left: b.x, right: b.x + b.width }; }).sort((a, b) => a.left - b.left);
    return { dates, grid: svg.querySelectorAll('.history-date-line').length, width: Number(svg.getAttribute('width')),
             lineStart: Number(svg.querySelector('path').getAttribute('d').split(/\s+/)[1]) };
}"""

def pick(page, label):
    page.click(f"#history-range .chip:text-is('{label}')")
    return page.evaluate(READ)

def texts(r):
    return [d["text"] for d in r["dates"]]

def apart(r):
    d = r["dates"]
    return all(b["left"] - a["right"] >= 5.5 for a, b in zip(d, d[1:])) and d[0]["left"] >= 0 and d[-1]["right"] <= r["width"]

with sync_playwright() as p:
    b = p.chromium.launch()
    page = load(b, 5)
    r = pick(page, "1 month")
    check("1 month: Mondays, one grid line each (7 Dec is too close to Today to be named), then Today", texts(r) == ["9 Nov", "16 Nov", "23 Nov", "30 Nov", "Today"] and r["grid"] == 5, [texts(r), r["grid"]])
    check("1 month: the axis covers the month, so the line starts near the right", r["lineStart"] > r["width"] * 0.6, r["lineStart"])
    r = pick(page, "3 months")
    check("3 months: the first of each month", texts(r) == ["Oct", "Nov", "Today"] and r["grid"] == 3, texts(r))
    r = pick(page, "1 year")
    check("1 year: every second month", texts(r) == ["Jan", "Mar", "May", "Jul", "Sept", "Today"] and r["grid"] == 6, texts(r))
    r = pick(page, "All")
    check("All with a few days: the start date and Today, line from the left edge", texts(r) == ["4 Dec", "Today"] and r["lineStart"] == 38, [texts(r), r["lineStart"]])
    page.close()
    for days, name in ((5, "a few days"), (90, "3 months"), (800, "over 2 years")):
        page = load(b, days, 320)
        for label in ("1 month", "3 months", "1 year", "All"):
            r = pick(page, label)
            check(f"320 px, {name}, {label}: dates don't touch or leave the graph", apart(r) and r["dates"][-1]["text"] == "Today" and len(r["dates"]) >= 2, r["dates"])
        if days == 800:
            check("All over 2 years: months are spaced out and carry a year", any(t.endswith(" 2025") or t.endswith(" 2026") for t in texts(r)) and r["grid"] <= 14, [texts(r), r["grid"]])
        page.close()
    b.close()

check("no page errors", not errors, errors)
sys.exit(1 if failed else 0)
