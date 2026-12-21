"""LV5 (v230): in Compare only, tapping "(you have 7)" unrolls the stage split. New behaviour only.
Serve the repo first (run_all.py does), then: python3 tests/test_v230_lv5.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from common import paste_army_list
from launch_helpers import leave_launch
import fold_opener

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

PAINTED, PRIMED = 5, 3   # default stages: 3 Primed, 5 Tabletop ready

def unit(i, name, stage, count, each=None):
    u = {"id": i, "name": name, "hobby": "", "faction": "", "stage": stage, "count": count, "repaint": False,
         "added": "2026-12-01", "log": [["2026-12-01", min(stage, 1)]]}
    if each:
        u["each"] = True; u["stages"] = each; u["stage"] = min(each); u["count"] = len(each)
    return u

def load(b, text, owned, settings=None, width=390, scheme="dark"):
    page = b.new_page(viewport={"width": width, "height": 844}, color_scheme=scheme)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    fold_opener.open_cards_on_load(page)
    page.goto(BASE + "/manifest.json")
    page.evaluate("(a) => { localStorage.clear(); localStorage.setItem('mini-tracker-models', a[0]); if (a[1]) localStorage.setItem('shades-of-grey-settings', a[1]); }",
                  [json.dumps(owned), json.dumps(settings) if settings else ""])
    page.goto(BASE + "/index.html")
    page.wait_for_function("() => window.minifolioStarted === true")
    leave_launch(page)
    page.click('.tabs button[data-tab="units"]')
    paste_army_list(page)
    page.fill("#wh-text", text)
    page.evaluate("() => document.getElementById('wh-read').click()")
    page.wait_for_selector("#review:not(.hidden)")
    page.evaluate("() => document.querySelector('#review .mode-button[data-mode=\"compare\"]').click()")
    page.wait_for_selector("#review-compare:not(.hidden)")
    return page

def split(page, i=0):
    return page.evaluate("(i) => { const d = document.querySelectorAll('#review-compare .cmp-split')[i]; return d ? [d.hidden, d.textContent] : null; }", i)

with sync_playwright() as p:
    b = p.chromium.launch()
    page = load(b, "1x Kilo", [unit(1, "Kilo", PAINTED, 4), unit(2, "Kilo", PRIMED, 3)])
    btn = page.locator("#review-compare button.cmp-more")
    check("note is a button reading (you have 7), closed by default", btn.count() == 1 and btn.inner_text().strip() == "(you have 7)"
          and btn.get_attribute("aria-expanded") == "false" and split(page)[0] is True, split(page))
    btn.click()
    check("tap opens: 4 Tabletop ready, 3 Primed (furthest along first, every model owned)",
          btn.get_attribute("aria-expanded") == "true" and split(page) == [False, "4 Tabletop ready, 3 Primed"], split(page))
    btn.click()
    check("tap again closes", btn.get_attribute("aria-expanded") == "false" and split(page)[0] is True)
    btn.focus(); page.keyboard.press("Enter")
    ok1 = btn.get_attribute("aria-expanded") == "true"
    page.keyboard.press("Space")
    check("keyboard: Enter opens, Space closes", ok1 and btn.get_attribute("aria-expanded") == "false")
    box = page.evaluate("() => { const e = document.querySelector('#review-compare .cmp-more'); const s = getComputedStyle(e, '::before'); return [parseFloat(s.height), e.tabIndex]; }")
    check("tap area is at least 44 px high and focusable", box[0] >= 44 and box[1] == 0, box)
    check("totals and copy text unchanged", page.inner_text("#review-summary") == "You have 1 of the 1 model this list needs.")
    page.close()

    # model by model unit plus two units of the same name are counted together; two names open independently
    page = load(b, "1x Kilo\n1x Lima\n2x Mike", [unit(1, "Kilo", 0, 3, each=[PAINTED, PAINTED, PRIMED]), unit(2, "Kilo", PRIMED, 2),
                                                   unit(3, "Lima", PAINTED, 2), unit(4, "Mike", PRIMED, 5), unit(5, "Mike", 1, 1)])
    page.locator("#review-compare button.cmp-more").nth(0).click()
    page.locator("#review-compare button.cmp-more").nth(1).click()
    ss = page.evaluate("() => [...document.querySelectorAll('#review-compare .cmp-split')].map(d => [d.hidden, d.textContent])")
    texts = sorted(x[1] for x in ss)
    check("each-model unit and a second unit of the same name are counted together; opening one leaves others open",
          ("2 Tabletop ready, 3 Primed" in texts and "5 Primed, 1 Part assembled" in texts), ss)
    page.close()

    # renamed stages
    names = ["Raw", "Cut", "Built", "Undercoat", "Basecoat", "Finished", "Shiny", "Display"]
    page = load(b, "1x Kilo", [unit(1, "Kilo", 5, 4), unit(2, "Kilo", 3, 3)], settings={"stages": names})
    page.locator("#review-compare button.cmp-more").click()
    check("renamed stages show the renamed names", split(page)[1] == "4 Finished, 3 Undercoat", split(page))
    page.close()

    # a long stage name wraps; widths and themes
    long = "A very long stage name that needs to wrap onto several lines on a narrow phone"
    names = ["Raw", "Cut", "Built", long, "Basecoat", "Finished", "Shiny", "Display"]
    for width in (320, 360, 390):
        for scheme in ("light", "dark"):
            page = load(b, "1x Kilo", [unit(1, "Kilo", 5, 4), unit(2, "Kilo", 3, 3)], settings={"stages": names}, width=width, scheme=scheme)
            page.locator("#review-compare button.cmp-more").click()
            ok = page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            check("%d px %s: open with a long stage name, no sideways scroll" % (width, scheme), ok)
            page.close()
    # a new Compare starts closed
    page = load(b, "1x Kilo", [unit(1, "Kilo", PAINTED, 4), unit(2, "Kilo", PRIMED, 3)])
    page.locator("#review-compare button.cmp-more").click()
    page.evaluate("() => { document.querySelector('#review .mode-button[data-mode=\"add\"]').click(); document.querySelector('#review .mode-button[data-mode=\"compare\"]').click(); }")
    check("opening state is not kept: Compare drawn again starts closed", split(page)[0] is True, split(page))
    page.close()
    check("no console errors", not errors, errors)
    b.close()
sys.exit(1 if failed else 0)
