"""LV3 (v228): Compare only counts MODELS, not units. How your units or the list are split no longer matters; your furthest-along models are used first.
New behaviour only: the three cases a tester found, a partly owned name, rows of one name adding up, nothing owned, the person's own stages, Copy missing as
text, Add missing to wish list, nothing else changing, Add and Replace still working by unit, and the layout. Version, files and the Updates entry live in
test_version_plumbing.py.
Serve the repo first (run_all.py does), then: python3 tests/test_v228_lv3.py"""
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

def headings(page):
    return page.evaluate("() => [...document.querySelectorAll('#review-compare h3')].map(h => h.textContent)")

def rows(page, title):
    return page.evaluate("""(t) => { const g = [...document.querySelectorAll('#review-compare .cmp-group')].find(x => x.querySelector('h3').textContent === t);
        return g ? [...g.querySelectorAll('.cmp-row')].map(r => [r.querySelector('span').childNodes[0].textContent, r.querySelector('.cmp-n').textContent]) : []; }""", title)

def paint(page):
    """Needs painting as [(stage heading, dot colour, [(name, right-hand text)])] in the order shown."""
    return page.evaluate("""() => {
        const g = [...document.querySelectorAll('#review-compare .cmp-group')].find(x => x.querySelector('h3').textContent === 'Needs painting');
        if (!g) return [];
        return [...g.querySelectorAll('h4')].map(h => [h.textContent, getComputedStyle(h.querySelector('.dot')).backgroundColor,
            [...h.nextElementSibling.querySelectorAll('.cmp-row')].map(r => [r.querySelector('span').childNodes[0].textContent, r.querySelector('.cmp-n').textContent])]);
    }""")

def total(page): return page.inner_text("#review-summary")
def stored(page): return page.evaluate("() => (JSON.parse(localStorage.getItem('shades-of-grey-settings') || '{}').modelWishes || []).map(w => [w.name, w.count])")
def toast(page): return page.inner_text("#toast-text") if page.is_visible("#toast-text") else ""
def rgb(h): return "rgb(%d, %d, %d)" % tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

def fits(page):
    return page.evaluate("document.documentElement.scrollWidth <= innerWidth") and \
        page.evaluate("() => [...document.querySelectorAll('#review-compare button, #review-mode .mode-button:not(.hidden), #review-cancel')].every(x => x.getBoundingClientRect().height >= 43.5)")

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---- case A: the list splits one model three ways (6 + 3 + 3), I own 12 painted ----
    LIST_A = "6x Gargoyles\n3x Gargoyles\n3x Gargoyles"
    for label, owned in (("in one unit of 12", [unit(1, "Gargoyles", PAINTED, 12)]),
                         ("as 6 + 3 + 3", [unit(1, "Gargoyles", PAINTED, 6), unit(2, "Gargoyles", PAINTED, 3), unit(3, "Gargoyles", PAINTED, 3)])):
        page = load(b, LIST_A, owned)
        check("case A %s: nothing missing, nothing to paint, all 12 Ready" % label,
              rows(page, "Missing") == [] and paint(page) == [] and rows(page, "Ready") == [["Gargoyles", "12 models"]] and headings(page) == ["Missing", "Ready"], (headings(page), rows(page, "Ready")))
        check("case A %s: totals line is models only" % label, total(page) == "You have 12 of the 12 models this list needs.", total(page))
        page.close()

    # ---- case B: the list wants 3 + 3, I own 6 painted and 6 primed ----
    LIST_B = "3x Alpha\n3x Alpha"
    two_units = [unit(1, "Alpha", PAINTED, 6), unit(2, "Alpha", PRIMED, 6)]
    one_each = [unit(1, "Alpha", PAINTED, 12, each=[PAINTED] * 6 + [PRIMED] * 6)]
    for label, owned in (("two units", two_units), ("one unit tracked model by model", one_each)):
        page = load(b, LIST_B, owned)
        check("case B (%s): Ready 6, nothing under Needs painting, nothing missing" % label,
              rows(page, "Ready") == [["Alpha", "6 models"]] and paint(page) == [] and rows(page, "Missing") == [] and total(page) == "You have 6 of the 6 models this list needs.",
              (rows(page, "Ready"), paint(page), total(page)))
        page.close()

    # ---- partly owned (list 12, I own 5 painted and 3 primed), and a name split across several stages ----
    page = load(b, "12x Alpha\n9x Zulu", [unit(1, "Alpha", PAINTED, 5), unit(2, "Alpha", PRIMED, 3), unit(3, "Zulu", PAINTED, 4), unit(4, "Zulu", 4, 2), unit(5, "Zulu", PRIMED, 2), unit(6, "Zulu", 0, 9)])
    pt = paint(page)
    check("partly owned: Alpha Ready 5, Primed 3, Missing 4 of 12; the totals count both names (17 of 21)",
          ["Alpha", "5 models"] in rows(page, "Ready") and ["Alpha", "3 models"] in [r for h, _, rr in pt if h == "Primed" for r in rr]
          and rows(page, "Missing") == [["Alpha", "4 of 12"]] and total(page) == "You have 17 of the 21 models this list needs.", (rows(page, "Ready"), pt, rows(page, "Missing"), total(page)))
    check("headings keep the order: Missing, Needs painting, Ready", headings(page) == ["Missing", "Needs painting", "Ready"], headings(page))
    check("a name split across stages appears once under each: Zulu Ready 4, then Part painted 2, Primed 2, Unassembled 1 (furthest along first)",
          ["Zulu", "4 models"] in rows(page, "Ready") and [h for h, _, _ in pt] == ["Part painted", "Primed", "Unassembled"]
          and [r for h, _, rr in pt if h == "Unassembled" for r in rr] == [["Zulu", "1 model"]], (rows(page, "Ready"), pt))
    page.close()

    # ---- rows of one name add together; owning nothing ----
    page = load(b, "5x Bravo\n4x Bravo\n2x Charlie", [])
    check("two rows of one name add together, and owning nothing makes everything missing with the totals adding up",
          rows(page, "Missing") == [["Bravo", "9"], ["Charlie", "2"]] and headings(page) == ["Missing"] and total(page) == "You have 0 of the 11 models this list needs.", (rows(page, "Missing"), total(page)))
    page.close()

    # ---- names: exact first for every name, then close; each model used once ----
    page = load(b, "5x Intercessor Squad\n5x Assault Intercessor Squad\n2x Winged Hive Tyrant\n1x Kilo",
                [unit(1, "Intercessor Squad", PAINTED, 5), unit(2, "Hive Tyrant", PAINTED, 1), unit(3, "Hive Tyrant", PRIMED, 1),
                 unit(4, "Kilo", PAINTED, 4), unit(5, "Kilo", PRIMED, 3)])
    ready, pt = rows(page, "Ready"), paint(page)
    check("exact before close: the one unit of 5 goes to its own name, the Assault version is missing 5",
          ["Intercessor Squad", "5 models"] in ready and rows(page, "Missing") == [["Assault Intercessor Squad", "5"]], (ready, rows(page, "Missing")))
    note = page.evaluate("() => [...document.querySelectorAll('#review-compare .meta')].map(m => m.textContent)")
    check("a close match pools your units, uses the furthest along first (Ready 1, Primed 1), and says what you have",
          ["Winged Hive Tyrant", "1 model"] in ready and [r for h, _, rr in pt if h == "Primed" for r in rr] == [["Winged Hive Tyrant", "1 model"]] and note == ['You have: "Hive Tyrant"'] * 2, (ready, pt, note))
    check("case C: the list has 1, I own 4 painted and 3 primed: Ready 1, nothing else for it",
          ["Kilo", "1 model"] in ready and not any(r[0] == "Kilo" for h, _, rr in pt for r in rr) and not any(r[0] == "Kilo" for r in rows(page, "Missing")), (ready, pt))
    page.close()

    # ---- the person's own stages (the LV2 setup) ----
    seven = ["Box", "Clipped", "Black", "Base", "Layers", "Shaded", "Finished"]
    colours = ["#ff6b6b", "#ffd166", "#06d6a0", "#4cc9f0", "#c77dff", "#f4a261", "#90be6d"]
    LIST_S = "5x Echo\n8x Zulu"
    on7 = [unit(1, "Echo", 6, 5, each=[6, 6, 6, 6, 1]),            # tracked model by model: 4 Finished, 1 Clipped
           unit(2, "Zulu", 6, 5), unit(3, "Zulu", 2, 3)]            # 5 Finished, 3 Black
    page = load(b, LIST_S, on7, {"stages": seven, "doneFrom": 3, "useCustom": True, "customColours": colours})
    pt = paint(page)
    check("renamed stages, Done at Base: headings and colours are the person's, furthest along first; a model-by-model unit counts each model at its stage",
          [(h, c, r) for h, c, r in pt] == [("Black", rgb(colours[2]), [["Zulu", "3 models"]]), ("Clipped", rgb(colours[1]), [["Echo", "1 model"]])]
          and rows(page, "Ready") == [["Echo", "4 models"], ["Zulu", "5 models"]] and rows(page, "Missing") == [], (pt, rows(page, "Ready")))
    page.close()
    page = load(b, LIST_S, on7, {"stages": seven, "doneFrom": 6, "useCustom": True, "customColours": colours})
    check("Done moved up to Finished: the same models, Ready now only the Finished ones, and Base is no longer a Done stage",
          rows(page, "Ready") == [["Echo", "4 models"], ["Zulu", "5 models"]] and [h for h, _, _ in paint(page)] == ["Black", "Clipped"], (rows(page, "Ready"), paint(page)))
    page.close()
    # a shorter list: Zulu saved at stage 9 and 5 (past the end of 3 stages) counts as the first stage, as now
    three = [unit(1, "Echo", 2, 5, each=[2, 2, 2, 2, 1]), unit(2, "Zulu", 9, 5), unit(3, "Zulu", 1, 3)]
    page = load(b, LIST_S, three, {"stages": ["Raw", "Started", "Finished"], "doneFrom": 2})
    check("a shorter stage list: a stage past the end counts as the first, and nothing breaks",
          rows(page, "Ready") == [["Echo", "4 models"]] and [(h, r) for h, _, r in paint(page)] == [("Started", [["Echo", "1 model"], ["Zulu", "3 models"]]), ("Raw", [["Zulu", "5 models"]])], (rows(page, "Ready"), paint(page)))
    page.close()
    # a longer list (10 stages): colours follow, 360 px light and dark fit
    ten = ["Unboxed", "Cleaned", "Built", "Primed", "Base coats", "Shading", "Highlights and edge glazing complete", "Details", "Based", "Varnished"]
    c10 = ["#ff6b6b", "#ffd166", "#06d6a0", "#4cc9f0", "#c77dff", "#f4a261", "#e9c46a", "#90be6d", "#f72585", "#4895ef"]
    on10 = [unit(1, "Echo", 9, 3), unit(2, "Echo", 6, 2), unit(3, "Zulu", 1, 8)]
    page = load(b, LIST_S, on10, {"stages": ten, "doneFrom": 8, "useCustom": True, "customColours": c10}, width=360)
    check("a longer stage list: headings and colours follow the person's list",
          [(h, c) for h, c, _ in paint(page)] == [(ten[6], rgb(c10[6])), (ten[1], rgb(c10[1]))] and rows(page, "Ready") == [["Echo", "3 models"]], (paint(page), rows(page, "Ready")))
    check("10 stages with a long name at 360 px dark fits", fits(page))
    page.close()

    # ---- Copy missing as text and Add missing to wish list use the new numbers ----
    LIST_W = "10x Alpha\n3x Alpha\n5x Bravo\n2x Charlie\n1x Delta"
    owned = [unit(1, "Alpha", PAINTED, 4), unit(2, "Alpha", PRIMED, 3), unit(3, "Charlie", PAINTED, 2), unit(4, "Delta", PAINTED, 1)]
    page = load(b, LIST_W, owned, {"modelWishes": [{"id": 1, "name": "bravo", "count": 2, "game": "", "faction": "", "really": False, "note": "", "added": "2026-12-01"}]})
    check("Missing: one row per name with the models missing (13 needed, 7 owned)", rows(page, "Missing") == [["Alpha", "6 of 13"], ["Bravo", "5"]], rows(page, "Missing"))
    page.evaluate("() => { window.__copied = null; navigator.clipboard.writeText = (t) => { window.__copied = t; return Promise.resolve(); }; }")
    page.click("#review-compare .cmp-copy")
    page.wait_for_timeout(150)
    check("Copy missing as text: one line per name, from the new numbers", (page.evaluate("window.__copied") or "").split("\n") == ["Alpha, 6", "Bravo, 5"], page.evaluate("window.__copied"))
    btn = page.inner_text("#review-compare .cmp-wish")
    check("the button counts wishes to add, and skips a name already on the list (Bravo)", btn == "Add missing to wish list (1)", btn)
    page.click("#review-compare .cmp-wish")
    page.wait_for_timeout(200)
    check("one wish per name with the models missing as its count (6, not 6 + 3 + ...); duplicate skipped",
          stored(page) == [["bravo", 2], ["Alpha", 6]] and toast(page) == "Added 1. 1 was already on your wish list.", (stored(page), toast(page)))
    page.click("#toast-undo")
    page.wait_for_timeout(200)
    check("Undo takes out only what was added", stored(page) == [["bravo", 2]], stored(page))
    page.close()

    # ---- Compare only changes nothing; Add and Replace still work by unit ----
    owned = [unit(1, "Gargoyles", PAINTED, 12), unit(2, "Lictor", PRIMED, 1)]
    page = load(b, LIST_A, owned, compare=False)
    before = page.evaluate("() => JSON.stringify(Object.entries(localStorage))")
    page.evaluate("() => document.querySelector('#review .mode-button[data-mode=\"compare\"]').click()")
    page.wait_for_selector("#review-compare:not(.hidden)")
    after = page.evaluate("() => JSON.stringify(Object.entries(localStorage))")
    check("Compare only changes nothing stored (collection, stages, counts) and shows no Undo toast", before == after and not page.is_visible("#toast-undo"))
    page.evaluate("() => document.querySelector('#review .mode-button[data-mode=\"add\"]').click()")
    page.wait_for_timeout(150)
    tags = page.evaluate("() => [...document.querySelectorAll('#review-list .review-row .tag')].map(t => t.textContent)")
    check("the clash check still works by unit: one row matches your unit, the other two are new", tags == ["already have", "new", "new"], tags)
    page.evaluate("() => document.querySelector('#review .mode-button[data-mode=\"replace\"]').click()")
    page.wait_for_timeout(150)
    check("Replace still replaces by unit (3 rows, 3 units)", page.inner_text("#review-go") == "Replace with 3 units", page.inner_text("#review-go"))
    page.close()

    # ---- layout: a long list (35 rows), empty collection and a collection, three widths, light and dark ----
    LONG = "\n".join("%dx Long Unit Name Number %d With Extra Words" % (3 + i % 4, i) for i in range(1, 36))
    owned_long = [unit(1, "Long Unit Name Number 1 With Extra Words", PAINTED, 10), unit(2, "Long Unit Name Number 2 With Extra Words", PRIMED, 2)]
    for width, scheme, own in ((320, "light", []), (320, "dark", owned_long), (360, "light", owned_long), (390, "dark", [])):
        page = load(b, LONG, own, width=width, scheme=scheme)
        n = len(rows(page, "Missing"))
        check("35-row list, %s collection, %d px %s: %d missing rows, no sideways scroll, tap targets 44 px" % ("empty" if not own else "small", width, scheme, n),
              n >= (35 if not own else 33) and fits(page), n)
        page.close()

    check("no console errors", not errors, errors)
    b.close()

print("FAILED: " + ", ".join(failed) if failed else "All passed")
sys.exit(1 if failed else 0)
