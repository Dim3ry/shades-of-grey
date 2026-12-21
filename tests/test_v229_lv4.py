"""LV4 (v229): Compare only says "(you have N)" once per name when you own more models than the list needs. New behaviour only.
Serve the repo first (run_all.py does), then: python3 tests/test_v229_lv4.py"""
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

# The default stages: 3 is Primed, 4 Part painted, 5 Tabletop ready (where Done starts), 7 Display ready.
PAINTED, PRIMED = 5, 3

def unit(i, name, stage, count, each=None, faction=""):
    u = {"id": i, "name": name, "hobby": "", "faction": faction, "stage": stage, "count": count, "repaint": False,
         "added": "2026-12-01", "log": [["2026-12-01", min(stage, 1)]]}
    if each:
        u["each"] = True; u["stages"] = each; u["stage"] = min(each); u["count"] = len(each)
    return u

def load(b, text, owned, settings=None, width=390, scheme="dark", compare=True):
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
    if compare:
        page.evaluate("() => document.querySelector('#review .mode-button[data-mode=\"compare\"]').click()")
        page.wait_for_selector("#review-compare:not(.hidden)")
    return page


def notes(page):
    return page.evaluate("""() => [...document.querySelectorAll('#review-compare .cmp-row')].map(r => [r.closest('.cmp-group').querySelector('h3').textContent, r.querySelector('span').childNodes[0].textContent, (r.querySelector('.cmp-more') ? ' ' + r.querySelector('.cmp-more').textContent : '')])   // LV5: the note is a button now""")
def copy_text(page):
    page.evaluate("() => { window.__c = ''; navigator.clipboard.writeText = (t) => { window.__c = t; return Promise.resolve(); }; }")
    page.click("#review-compare .cmp-copy:not(.cmp-wish)")
    return page.evaluate("() => window.__c")

with sync_playwright() as p:
    b = p.chromium.launch()
    # champion: list 1, own 4 painted and 3 primed
    page = load(b, "1x Kilo", [unit(1, "Kilo", PAINTED, 4), unit(2, "Kilo", PRIMED, 3)])
    n = notes(page)
    check("list 1, own 4 painted + 3 primed: Kilo shows (you have 7) once", [x for x in n if x[2]] == [["Ready", "Kilo", " (you have 7)"]], n)
    check("totals line unchanged", page.inner_text("#review-summary") == "You have 1 of the 1 model this list needs.", page.inner_text("#review-summary"))
    page.close()
    # exact amount or fewer: no note
    page = load(b, "4x Alpha\n5x Bravo", [unit(1, "Alpha", PAINTED, 4), unit(2, "Bravo", PAINTED, 2)])
    check("exactly enough, or fewer than needed: no note anywhere", not any(x[2] for x in notes(page)), notes(page))
    check("Missing rows never carry a note", all(x[2] == "" for x in notes(page) if x[0] == "Missing"))
    ct = copy_text(page)
    check("Copy missing as text unchanged", ct == "Bravo, 3", ct)
    page.close()
    # a name split across stage groups: note once, on the furthest-along row
    page = load(b, "6x Zulu", [unit(1, "Zulu", PAINTED, 2), unit(2, "Zulu", 4, 2), unit(3, "Zulu", PRIMED, 2), unit(4, "Zulu", PRIMED, 3)])
    n = notes(page)
    check("name split over several stage groups: note (you have 9) once, on the first row shown", [x[2] for x in n].count(" (you have 9)") == 1 and n[0][2] == " (you have 9)" and len(n) > 1, n)
    page.close()
    page = load(b, "3x Yankee", [unit(1, "Yankee", PRIMED, 2), unit(2, "Yankee", 4, 2), unit(3, "Yankee", 1, 1)])
    n = notes(page)
    check("all in Needs painting: note once, on the furthest-along row", [x for x in n if x[2]] == [["Needs painting", "Yankee", " (you have 5)"]] and n[0][2], n)
    page.close()
    # layout and look, widths and themes
    for width in (320, 360, 390):
        for scheme in ("light", "dark"):
            page = load(b, "1x Kilo\n2x Averyveryverylongmodelnamethatwillneedtowrapontoanewline", [unit(1, "Kilo", PAINTED, 4), unit(2, "Averyveryverylongmodelnamethatwillneedtowrapontoanewline", PAINTED, 9)], width=width, scheme=scheme)
            ok = page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            st = page.evaluate("() => { const e = document.querySelector('#review-compare .cmp-more'); const s = getComputedStyle(e); return [s.backgroundColor, s.borderTopWidth, e.children.length]; }")   # LV5: the note is a button now, still no fill or border
            check("%d px %s: no sideways scroll, plain text note (no badge)" % (width, scheme), ok and st[0] == "rgba(0, 0, 0, 0)" and st[1] == "0px" and st[2] == 0, (ok, st))
            page.close()
    check("no console errors", not errors, errors)
    b.close()
sys.exit(1 if failed else 0)
