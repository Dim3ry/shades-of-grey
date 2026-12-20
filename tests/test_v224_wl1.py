"""WL1b (v224): the wish list limit stops at the moment of adding, and "Add missing to wish list" shows (and adds) exactly what is new.
Part 1: the 2,000th wish adds, the 2,001st does not (message, form stays open), nothing is lost after a reload, Undo never pushes past 2,000,
Compare adds only what fits and says how many did not.
Part 2: the same unit twice adds once, a unit already wished is skipped, the button's number is what pressing adds, and with nothing left the button goes.
Serve the repo first (run_all.py does), then: python3 tests/test_v224_wl1.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from common import paste_army_list
from launch_helpers import leave_launch

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
FULL = "Your wish list is full (2,000). Remove one to add another."
failed = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

def wish(i, name, count=1):
    return {"id": i, "name": name, "count": count, "game": "", "faction": "", "really": False, "note": "", "added": "2026-12-01"}

def start(b, wishes):
    page = b.new_page(viewport={"width": 390, "height": 844})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/manifest.json")
    page.evaluate("(a) => { localStorage.clear(); localStorage.setItem('shades-of-grey-settings', a); }", json.dumps({"modelWishes": wishes}))
    page.goto(BASE + "/index.html")
    page.wait_for_timeout(300)
    leave_launch(page)
    return page

def compare(page, text):
    page.click('.tabs button[data-tab="units"]')
    paste_army_list(page)
    page.fill("#wh-text", text)
    page.evaluate("() => document.getElementById('wh-read').click()")
    page.wait_for_selector("#review:not(.hidden)")
    page.evaluate("() => document.querySelector('#review .mode-button[data-mode=\"compare\"]').click()")
    page.wait_for_selector("#review-compare:not(.hidden)")

stored = lambda p: p.evaluate("() => (JSON.parse(localStorage.getItem('shades-of-grey-settings') || '{}').modelWishes || []).map(w => [w.name, w.count])")
toast = lambda p: p.inner_text("#toast-text") if p.is_visible("#toast-text") else ""
button = lambda p: p.inner_text("#review-compare .cmp-wish") if p.locator("#review-compare .cmp-wish").count() else None
errors = []

def hand_add(page, name):
    page.click("#wish-add")
    page.fill(".wish-form .w-name", name)
    page.click(".wish-form button[type=submit]")
    page.wait_for_timeout(200)

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---- Part 1: adding by hand ----
    page = start(b, [wish(i, "Pad %d" % i) for i in range(1, 2000)])   # 1,999 wishes
    page.click('.tabs button[data-tab="units"]')
    page.evaluate("() => setModelsView('wishes')")
    hand_add(page, "Number 2000")
    check("the 2,000th wish is added", len(stored(page)) == 2000 and stored(page)[-1][0] == "Number 2000" and toast(page) == "Added Number 2000", (len(stored(page)), toast(page)))
    hand_add(page, "Number 2001")
    check("the 2,001st is not added and the message says why", len(stored(page)) == 2000 and toast(page) == FULL, (len(stored(page)), toast(page)))
    check("the form stays open with what was typed", page.locator(".wish-form").count() == 1 and page.input_value(".wish-form .w-name") == "Number 2001")
    page.click(".wish-form .w-cancel")
    page.reload(); page.wait_for_timeout(400); leave_launch(page)
    check("after a reload nothing is lost: still 2,000, ending with the 2,000th",
          page.evaluate("() => wishes().length") == 2000 and page.evaluate("() => wishes()[1999].name") == "Number 2000")

    # a place freed by removing one is usable again
    page.click('.tabs button[data-tab="units"]')
    page.evaluate("() => setModelsView('wishes')")
    page.evaluate("() => document.querySelector('#wish-list .wish-info').click()")
    page.click(".wish-form .w-delete")
    page.wait_for_timeout(200)
    hand_add(page, "Took the place")
    check("with one removed, one more fits", len(stored(page)) == 2000 and stored(page)[-1][0] == "Took the place")
    page.close()

    # ---- Part 1: the Compare button adds only what fits ----
    page = start(b, [wish(i, "Pad %d" % i) for i in range(1, 1999)])   # 1,998: room for two
    compare(page, "1x Alpha\n1x Bravo\n1x Charlie\n1x Delta")
    check("the button's number is what fits (2 of the 4 new)", button(page) == "Add missing to wish list (2)", button(page))
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(300)
    check("it adds 2 and reports how many did not fit",
          len(stored(page)) == 2000 and toast(page) == "Added 2. 2 didn't fit: the wish list holds 2,000.", (len(stored(page)), toast(page)))
    check("with the list full the button is replaced by the full message",
          button(page) is None and page.inner_text("#review-compare .cmp-wish-none") == FULL)
    page.reload(); page.wait_for_timeout(400); leave_launch(page)
    check("after a reload still 2,000: nothing silently dropped", page.evaluate("() => wishes().length") == 2000)
    page.close()

    # ---- Part 2: the same unit twice, units already wished, repeated presses ----
    page = start(b, [])
    compare(page, "4x Foxtrot\n3x Foxtrot\n2x Golf")
    check("the same unit twice counts once on the button", button(page) == "Add missing to wish list (2)", button(page))
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(250)
    check("pressing adds exactly that many, the repeated unit once with its counts added up",
          stored(page) == [["Foxtrot", 7], ["Golf", 2]] and toast(page) == "Added 2.", (stored(page), toast(page)))
    check("afterwards there is no button to press again, and a short line says why",
          button(page) is None and page.inner_text("#review-compare .cmp-wish-none") == "All on your wish list.")
    page.click("#toast-undo")
    page.wait_for_timeout(250)
    check("Undo takes them out and the button is back with the same number", stored(page) == [] and button(page) == "Add missing to wish list (2)", (stored(page), button(page)))
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(250)
    check("pressing after Undo adds them once, not twice", len(stored(page)) == 2, stored(page))
    page.close()

    page = start(b, [wish(1, "foxtrot", 9)])
    compare(page, "4x Foxtrot\n3x Foxtrot\n2x Golf\n1x Hotel")
    check("a unit already on the wish list is left out of the button's number", button(page) == "Add missing to wish list (2)", button(page))
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(250)
    check("only the new ones are added; the existing wish keeps its own count",
          stored(page) == [["foxtrot", 9], ["Golf", 2], ["Hotel", 1]] and toast(page) == "Added 2. 1 was already on your wish list.", (stored(page), toast(page)))
    page.close()

    page = start(b, [wish(1, "Golf", 1)])
    compare(page, "2x Golf")
    check("when every unit is already wished the button is not offered", button(page) is None and page.inner_text("#review-compare .cmp-wish-none") == "All on your wish list.")
    page.close()

    check("no errors in the page", errors == [], errors)
    b.close()

print("\n%d failed" % len(failed) if failed else "\nAll passed")
sys.exit(1 if failed else 0)
