"""UD1 tests for Minifolio: the Updates page shows Highlights (big entries) first and the smaller fixes in a closed fold-out. New behaviour only.
1. At most 5 Highlights, newest big entries first; at most 10 smaller fixes, grouped under their date, in a closed fold-out with the count.
2. An entry without the big flag counts as small.
3. An empty part gets no heading (no big entries, no small entries).
4. 320, 360 and 390 px wide, dark and light: no sideways scroll, fold-out button 44 px or more.
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t
import version_helpers as vh
from launch_helpers import leave_launch, open_settings

URL = f"http://localhost:{os.environ.get('SOG_PORT', '8765')}"
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def fake(n_big, n_small):
    out = []
    for i in range(n_big + n_small):
        e = {"version": f"v{900 - i}", "date": f"{20 - i // 3} Dec 2026", "changes": [f"line {i}"]}
        if i < n_big: e["big"] = True
        elif i % 2: e["big"] = False   # false and missing both mean small
        out.append(e)
    return out

def draw(page, entries):
    page.evaluate("(l) => renderUpdates(l)", entries)

def counts(page):
    return page.evaluate("""() => ({
      releases: document.querySelectorAll('#changelog .release').length,
      highlights: [...document.querySelectorAll('#changelog .updates-heading')].map(h => h.textContent),
      fold: document.querySelectorAll('#changelog details.small-fixes').length,
      summary: (document.querySelector('#changelog details.small-fixes > summary') || {}).textContent || '',
      smallEntries: document.querySelectorAll('#changelog .small-entry').length,
      days: [...document.querySelectorAll('#changelog .small-day h4')].map(h => h.textContent),
      open: !!(document.querySelector('#changelog details.small-fixes') || {}).open })""")

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL); page.evaluate("localStorage.clear()"); page.goto(URL); page.wait_for_timeout(400)
        leave_launch(page)
        open_settings(page)
        page.click('#more-seg button[data-page="updates"]'); page.wait_for_timeout(150)

        print("\n--- 1. The real page ---")
        entries = vh.changelog_entries(page)
        bigs = [e for e in entries if e.get("big") is True]
        c = counts(page)
        check("Highlights shows 5 entries, the newest big ones", c["releases"] == 5 and c["highlights"] == ["Highlights"], c)
        heads = page.evaluate("() => [...document.querySelectorAll('#changelog .release h3')].map(h => h.firstChild.textContent)")
        check("they are the newest big entries, newest first", heads == [vh.shown(e["version"]) for e in bigs[:5]], heads)
        check("Smaller fixes is a closed fold-out with the count", c["fold"] == 1 and not c["open"] and c["summary"] == f"Smaller fixes ({c['smallEntries']})" and c["smallEntries"] == 10, c)
        check("the small ones are grouped under dates", len(c["days"]) >= 1 and c["days"][0] == [e for e in entries if e.get("big") is not True][0]["date"], c["days"])
        check("the feedback card and link are still there", page.is_visible("#feedback-link") and "Bugs and ideas" in page.inner_text("#view-updates"))

        print("\n--- 2. Made-up lists ---")
        draw(page, fake(8, 15)); c = counts(page)
        check("never more than 5 Highlights and 10 smaller fixes", c["releases"] == 5 and c["smallEntries"] == 10, c)
        check("small entries with big false or no flag both count as small", c["smallEntries"] == 10 and c["summary"] == "Smaller fixes (10)", c)
        check("small entries under the same date share one date heading", len(c["days"]) == len(set(c["days"])) and len(c["days"]) < 10, c["days"])
        draw(page, fake(3, 2)); c = counts(page)
        check("fewer than 5 big: shows what exists", c["releases"] == 3 and c["smallEntries"] == 2, c)
        draw(page, fake(0, 4)); c = counts(page)
        check("no big entries: no Highlights heading", c["releases"] == 0 and c["highlights"] == [] and c["fold"] == 1, c)
        draw(page, fake(4, 0)); c = counts(page)
        check("no small entries: no Smaller fixes heading", c["fold"] == 0 and c["releases"] == 4 and c["highlights"] == ["Highlights"], c)
        draw(page, [{"version": "v1", "date": "1 Dec 2026", "changes": ["old, no flag"]}]); c = counts(page)
        check("an old entry with no flag counts as small", c["releases"] == 0 and c["smallEntries"] == 1, c)

        print("\n--- 3. Phone widths, dark and light ---")
        for appearance in ("dark", "light"):
            for width in (320, 360, 390):
                page.set_viewport_size({"width": width, "height": 800})
                page.goto(URL)
                page.evaluate("(a) => { localStorage.clear(); localStorage.setItem('shades-of-grey-settings', JSON.stringify({appearance: a})); }", appearance)
                page.goto(URL); page.wait_for_timeout(400); leave_launch(page); open_settings(page)
                page.click('#more-seg button[data-page="updates"]'); page.wait_for_timeout(150)
                page.evaluate("document.querySelector('#changelog details.small-fixes').open = true")
                tag = f"{appearance} {width}px"
                check(f"{tag}: no sideways scroll, fold-out button at least 44 px", t.no_sideways(page) and page.locator("#changelog details.small-fixes > summary").bounding_box()["height"] >= 43.5)
        check("no page error", not errors, errors)
        browser.close()
    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

if __name__ == "__main__":
    main()
