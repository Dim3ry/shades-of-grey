"""TL3 (v233): in the Progress timeline's bars, a model moved back out of Done leaves the bar it was in, and finished again
counts once, in the period of that latest move. New behaviour only. Serve the repo first (run_all.py does), then:
python3 tests/test_v233_tl3.py"""
import json, os, sys
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from launch_helpers import leave_launch

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []

def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

# Done is stage 5 or later. Painted per month (Sept, Oct, Nov, Dec) for one unit's diary.
MONTHS = """([count, log, each]) => {
    models = [{ id: 1, name: 'U', hobby: '', faction: '', stage: log[log.length - 1][1], count, added: log[0][0], log }];
    if (each) Object.assign(models[0], { each: true, stages: each, stage: Math.min(...each) });
    const data = historyData();
    return paintedPerPeriod(data.units, historyPeriods('all', data.today, dayNumber('2026-09-01'), 12).periods);
}"""

CASES = [
    ("batch: finished, moved back weeks later: gone from the earlier bar", 5,
     [["2026-09-01", 0], ["2026-09-10", 5], ["2026-11-20", 4]], None, [0, 0, 0, 0]),
    ("batch: finished again: once, in the later month", 5,
     [["2026-09-01", 0], ["2026-09-10", 5], ["2026-11-20", 4], ["2026-12-02", 5]], None, [0, 0, 0, 5]),
    ("batch: finished and moved back in the same month: nothing", 5,
     [["2026-09-01", 0], ["2026-10-03", 5], ["2026-10-20", 4]], None, [0, 0, 0, 0]),
    ("moving between two Done stages keeps the month it was finished", 2,
     [["2026-09-01", 0], ["2026-09-10", 5], ["2026-11-20", 6]], None, [2, 0, 0, 0]),
    ("added already Done and left alone: never counted", 4, [["2026-09-01", 5]], None, [0, 0, 0, 0]),
    ("added already Done, moved back, finished again: counted when finished", 4,
     [["2026-09-01", 5], ["2026-10-05", 2], ["2026-11-05", 5]], None, [0, 0, 4, 0]),
    ("one by one: the model moved back and redone moves to December, the other stays in October", 3,
     [["2026-10-01", 0], ["2026-10-10", 5, 0], ["2026-10-10", 5, 1], ["2026-11-01", 2, 0], ["2026-12-08", 5, 0]], [5, 5, 0], [0, 1, 0, 1]),
    ("one by one: a slip put right the same day, with another model moved between, changes nothing", 2,
     [["2026-10-01", 0], ["2026-10-10", 5, 0], ["2026-11-02", 4, 0], ["2026-11-02", 5, 1], ["2026-11-02", 5, 0]], [5, 5], [0, 1, 1, 0]),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce", service_workers="block", timezone_id="Europe/London")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.clock.set_system_time(datetime(2026, 12, 9, 12, tzinfo=timezone.utc))
    log = [["2026-09-01", 0], ["2026-09-10", 5], ["2026-11-20", 4]]
    page.goto(BASE + "/manifest.json")
    page.evaluate("(u) => { localStorage.clear(); localStorage.setItem('mini-tracker-models', u); localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'dashboard', historyView: 'bars' })); }",
                  json.dumps([{"id": 1, "name": "U", "hobby": "", "faction": "", "stage": 4, "count": 5, "added": "2026-09-01", "log": log}]))
    page.goto(BASE + "/index.html")
    page.wait_for_function("() => window.minifolioStarted === true")
    leave_launch(page)
    page.wait_for_selector("#history-note")
    check("on screen: the only painting was undone, so the empty line and no bars",
          page.text_content("#history-note") == "Nothing painted in this time." and page.locator("#history-chart svg").count() == 0)
    page.click("#history-view [data-hview=total]")
    rows = page.evaluate("() => [...document.querySelectorAll('#history-table tbody tr')].map(r => [...r.cells].map(c => c.textContent))")
    check("Total still shows the history: Painted 5 in September, 0 after",
          [r[2] for r in rows] == ["0", "0", "5", "0"] and page.evaluate("models[0].log") == log, rows)
    for name, count, diary, each, want in CASES:
        got = page.evaluate(MONTHS, [count, diary, each])
        check(name, got == want, got)
    b.close()

check("no page errors", not errors, errors)
sys.exit(1 if failed else 0)
