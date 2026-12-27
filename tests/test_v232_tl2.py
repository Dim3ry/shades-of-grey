"""TL2 (v232): the Progress timeline's Total | Each month switch, its painted bars, and the diary keeping the entry written when a
unit was added. New behaviour only. Serve the repo first (run_all.py does), then: python3 tests/test_v232_tl2.py"""
import json, os, sys
from datetime import date, datetime, timezone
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

def unit(i, name, count, log, **extra):
    """A unit added on the day of its first diary entry; its stage is where the diary ends (batch units)."""
    return {"id": i, "name": name, "hobby": "", "faction": "", "stage": log[-1][1], "count": count, "added": log[0][0], "log": log, **extra}

# Done is stage 5 or later.
UNITS = [
    unit(1, "Added done", 100, [["2026-09-02", 5]]),                                          # never counts
    unit(2, "Same day", 2, [["2026-12-07", 0], ["2026-12-07", 5]]),                           # 2, week of 7 Dec
    unit(3, "Batch", 5, [["2026-10-01", 0], ["2026-10-13", 5]]),                              # 5, October
    unit(4, "Moved back", 7, [["2026-10-01", 0], ["2026-11-03", 5], ["2026-11-04", 4]]),      # nothing: back in the same period
    unit(5, "Repaint", 3, [["2026-09-01", 0], ["2026-09-10", 5], ["2026-12-01", 2]]),         # TL3: moved back later, so nothing in September
    # tracked one by one: model 1 done in October, model 2 done in December, model 3 never
    {"id": 6, "name": "Each", "hobby": "", "faction": "", "stage": 1, "count": 3, "added": "2026-10-01", "each": True, "stages": [5, 6, 1],
     "log": [["2026-10-01", 1], ["2026-10-20", 5, 0], ["2026-12-08", 6, 1]]},
]
STAGES = ["Unassembled", "Part assembled", "Assembled", "Primed", "Part painted", "Tabletop ready", "Needs touch-ups", "Display ready"]

def load(b, units, settings=None, width=390):
    page = b.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce", service_workers="block", timezone_id="Europe/London")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.clock.set_system_time(datetime(TODAY.year, TODAY.month, TODAY.day, 12, tzinfo=timezone.utc))
    page.goto(BASE + "/manifest.json")
    page.evaluate("([u, s]) => { localStorage.clear(); localStorage.setItem('mini-tracker-models', u); localStorage.setItem('shades-of-grey-settings', s); }",
                  [json.dumps(units), json.dumps({"tab": "dashboard", "stages": STAGES, "doneFrom": 5, "examplesChecked": True,
                                                  "recipeExamplesChecked": True, **(settings or {})})])
    page.goto(BASE + "/index.html")
    page.wait_for_function("() => window.minifolioStarted === true")
    leave_launch(page)
    return page

def table(page):
    return page.evaluate("() => [...document.querySelectorAll('#history-table tr')].map(r => [...r.cells].map(c => c.textContent))")

READ = """() => { const s = document.querySelector('#history-chart svg'); return !s ? null : { label: s.getAttribute('aria-label'),
    counts: [...s.querySelectorAll('.history-bar-count')].map(t => t.textContent), bars: s.querySelectorAll('.history-bar').length,
    dates: [...s.querySelectorAll('.history-bar-date')].map(t => t.textContent) }; }"""

def pick(page, label):
    page.click(f"#history-range .chip:text-is('{label}')")
    return page.evaluate(READ)

def selected(page):
    return page.evaluate("() => [...document.querySelectorAll('#history-view button')].map(b => [b.textContent, b.getAttribute('aria-selected')])")

with sync_playwright() as p:
    b = p.chromium.launch()
    page = load(b, UNITS)
    page.wait_for_selector("#history-chart svg")
    check("the switch is shown, on Total, with 'Each month' on All", selected(page) == [["Total", "true"], ["Each month", "false"]], selected(page))
    height = page.evaluate("() => Math.min(...[...document.querySelectorAll('#history-view button')].map(b => b.getBoundingClientRect().height))")
    check("both halves are at least 44 px high", height >= 44, height)
    total_head = table(page)[0]
    page.focus("#history-view [data-hview=total]")
    page.keyboard.press("ArrowRight")
    r = page.evaluate(READ)
    check("the right arrow key switches to the bars, and focus follows",
          selected(page)[1][1] == "true" and page.evaluate("document.activeElement.dataset.hview") == "bars", selected(page))
    check("All: October 6, December 3; September (moved back since, TL3) and November have no bar or number",
          r["counts"] == ["6", "3"] and r["bars"] == 2 and r["dates"] == ["Sept", "Oct", "Nov", "Dec"], r)
    check("the Added key is hidden, Painted stays", page.is_hidden("#history-added-key") and page.is_visible("#history-legend"))
    check("the aria-label describes the bars",
          r["label"] == "Models painted each month. 9 in all. Oct 2026: 6. Dec 2026: 3.", r["label"])
    want = [["Month", "Painted"], ["Dec 2026", "3"], ["Nov 2026", "0"], ["Oct 2026", "6"], ["Sept 2026", "0"]]
    check("the table follows: months and painted counts, newest first", table(page) == want, table(page))
    r = pick(page, "1 month")
    check("1 month: 'Each week', Monday weeks, the same day unit counts (2 + 1 in the week of 7 Dec)",
          selected(page)[1][0] == "Each week" and r["counts"] == ["3"] and r["dates"][-1] == "7 Dec"
          and table(page)[:2] == [["Week from", "Painted"], ["7 Dec 2026", "3"]], [selected(page), r, table(page)])
    check("3 months: the last three calendar months", pick(page, "3 months")["dates"] == ["Oct", "Nov", "Dec"])
    pick(page, "1 year")
    check("1 year: the last twelve calendar months", len(table(page)) == 13 and table(page)[-1] == ["Jan 2026", "0"], table(page))

    page.reload()
    page.wait_for_function("() => window.minifolioStarted === true")
    leave_launch(page)
    page.wait_for_selector("#history-chart svg")
    check("the choice is remembered", selected(page)[1][1] == "true" and page.evaluate("!!document.querySelector('svg.history-bars')"), selected(page))
    check("and, like the period chips, is not in a backup", "historyView" not in page.evaluate("JSON.stringify(backupData())"))
    page.click("#history-view [data-hview=total]")
    check("back to Total: its table, Added key and label return",
          table(page)[0] == total_head == ["Date", "Added", "Painted", "Done"] and page.is_visible("#history-added-key")
          and page.evaluate(READ)["label"].startswith("Models added and painted over time."), table(page)[0])
    page.close()

    # The diary: an entry written when the unit was added is never written over; the next one that day still is.
    page = load(b, [unit(1, "Old", 1, [["2026-12-01", 0]])])
    log = page.evaluate("""() => { const m = addModel({ name: 'New', count: 4, hobby: '', faction: '', stage: 0 });
        setStage(m, 3); setStage(m, 5); render(); return m.log; }""")
    check("added and finished the same day: two entries, the later change replaced", log == [["2026-12-09", 0], ["2026-12-09", 5]], log)
    page.wait_for_selector("#history-chart svg")
    now = table(page)
    old_way = page.evaluate("""() => { const m = models.find(x => x.name === 'New'), kept = m.log; m.log = [kept[1]]; renderHistory();
        const t = [...document.querySelectorAll('#history-table tr')].map(r => [...r.cells].map(c => c.textContent)); m.log = kept; renderHistory(); return t; }""")
    check("Total's Added and Painted numbers are the same as with one entry a day", now == old_way and now[1] == ["Today", "5", "4", "80%"], [now, old_way])
    kept = page.evaluate("() => cleanModels(JSON.parse(JSON.stringify(backupData())).models).find(m => m.name === 'New').log")
    check("both entries survive a backup and restore", kept == log, kept)
    page.click("#history-view [data-hview=bars]")
    check("and it counts as painted", page.evaluate(READ)["counts"] == ["4"], page.evaluate(READ))
    page.close()

    page = load(b, [unit(1, "Bought painted", 30, [["2026-11-01", 5]])], {"historyView": "bars"})
    page.wait_for_selector("#history-note")
    check("nothing painted in the range: one short line, no chart, table or key",
          page.text_content("#history-note") == "Nothing painted in this time." and page.locator("#history-chart svg").count() == 0
          and page.is_hidden("#history-table-box") and page.is_hidden("#history-legend") and page.is_visible("#history-view"))
    page.close()

    page = load(b, [unit(1, "Today", 1, [["2026-12-09", 0]])], {"historyView": "bars"})
    check("a history starting today: as before, no switch",
          page.is_hidden("#history-view") and page.text_content("#history-note") == "Graph starts today.")
    page.close()

    # Over two years, on the narrowest phone: grouped, and no words touching or leaving the graph.
    page = load(b, [unit(1, "Long", 5, [["2024-05-01", 0], ["2024-06-12", 5]]), unit(2, "New", 2, [["2026-11-01", 0], ["2026-12-01", 5]])],
                {"historyView": "bars"}, width=320)
    page.wait_for_selector("#history-chart svg")
    for label in ("1 month", "3 months", "1 year", "All"):
        pick(page, label)
        bad = page.evaluate("""() => { const s = document.querySelector('#history-chart svg'), w = Number(s.getAttribute('width'));
            const b = [...s.querySelectorAll('text')].map(t => t.getBBox());
            return b.filter((a, i) => a.x < -0.5 || a.x + a.width > w + 0.5 || b.some((c, j) => j > i && Math.abs(a.y - c.y) < 6
                && a.x < c.x + c.width && c.x < a.x + a.width)).length; }""")
        check(f"320 px, over 2 years, {label}: no words touch or leave the graph", bad == 0, bad)
    check("All over 2 years is grouped by quarter", table(page)[0] == ["Quarter", "Painted"] and table(page)[-1] == ["Apr to Jun 2024", "5"], table(page))
    page.close()
    b.close()

check("no page errors", not errors, errors)
sys.exit(1 if failed else 0)
