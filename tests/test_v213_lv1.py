"""LV1 (v213): "Compare only" in the army list review lines a pasted list up against your collection and changes nothing.
Serve the repo first (run_all.py does), then: python3 tests/test_v213_lv1.py"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from common import paste_army_list
from launch_helpers import open_settings
import fold_opener

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
failed = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

NR = open(os.path.join(HERE, "new_recruit_tyranids.txt"), encoding="utf-8").read()
APP = open(os.path.join(HERE, "real_40k_tyranids.txt"), encoding="utf-8").read()
LONG = "Big list (3000 points)\n\nTyranids\nStrike Force (3000 points)\n\nCHARACTERS\n\n" + "\n".join(
    "Long Unit Name Number %d With Extra Words (50 points)\n  • %dx Warrior\n" % (i, 3 + i % 4) for i in range(1, 36))

def unit(i, name, stage, count):
    return {"id": i, "name": name, "hobby": "", "faction": "Tyranids", "stage": stage, "count": count, "repaint": False,
            "added": "2026-12-01", "log": [["2026-12-01", stage]]}

def fresh(b, width, scheme, owned):
    page = b.new_page(viewport={"width": width, "height": 844}, color_scheme=scheme)
    fold_opener.open_cards_on_load(page)
    page.goto(BASE + "/manifest.json")
    page.evaluate("(m) => { localStorage.clear(); localStorage.setItem('mini-tracker-models', m); }", json.dumps(owned))
    page.goto(BASE + "/index.html")
    page.wait_for_timeout(300)
    open_settings(page)
    page.click("#wh-button")
    return page

def read(page, text):
    page.evaluate("() => { document.getElementById('review')?.classList.add('hidden'); }")
    page.fill("#wh-text", text)
    page.click("#wh-read")
    page.wait_for_selector("#review:not(.hidden)")
    page.wait_for_timeout(150)

def compare(page):
    page.click('#review .mode-button[data-mode="compare"]')
    page.wait_for_timeout(100)

def group(page, title):
    """The rows under one heading of the summary, as [(name, right-hand text)]."""
    return page.evaluate("""(t) => { const g = [...document.querySelectorAll('#review-compare .cmp-group')].find(x => x.querySelector('h3').textContent === t);
        return g ? [...g.querySelectorAll('.cmp-row')].map(r => [r.querySelector('span').childNodes[0].textContent, r.querySelector('.cmp-n').textContent]) : null; }""", title)

def headings(page):
    return page.evaluate("() => [...document.querySelectorAll('#review-compare h3')].map(h => h.textContent)")

with sync_playwright() as p:
    b = p.chromium.launch()
    errors = []
    def watch(pg):
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    # ---- an empty collection: everything is missing ----
    page = fresh(b, 390, "dark", []); watch(page)
    read(page, NR)
    need = page.evaluate("() => [...document.querySelectorAll('#review-list input[type=number]')].reduce((t, i) => t + Number(i.value), 0)")
    check("Compare only is offered, Replace is not (nothing to replace)",
          page.is_visible('#review .mode-button[data-mode="compare"]') and not page.is_visible('#review .mode-button[data-mode="replace"]'))
    compare(page)
    miss = group(page, "Missing")
    # LV3 (v228): Compare only counts models, and rows of one name add up, so the 17 rows are 12 names and the totals line has no units.
    check("empty collection: totals line", page.inner_text("#review-summary") == "You have 0 of the %d models this list needs." % need, page.inner_text("#review-summary"))
    check("empty collection: all 12 names missing (17 rows, same names added up) and the numbers add up", len(miss) == 12 and sum(int(n) for _, n in miss) == need, (len(miss), need))
    check("no Ready or Needs painting heading when empty", headings(page) == ["Missing"], headings(page))
    check("tick boxes, Tick all and the Import button are hidden", not any(page.is_visible(s) for s in ("#review-list", "#review-go", "#review-all", "#review-none")))
    page.close()

    # ---- a collection: Ready, Needs painting, Missing ----
    owned = [unit(1, "Gargoyles", 5, 10),      # at "Tabletop ready" (Done starts here), full count: Ready
             unit(2, "Genestealers", 5, 5),    # done but only 5 of 10: Missing "5 of 10", not Ready
             unit(3, "Broodlord", 6, 1),       # one owned, list has two: one found, one missing
             unit(4, "Lictor", 3, 1),          # Primed
             unit(5, "Hive Tyrant", 4, 1),     # Part painted: just under Done, furthest of the unfinished
             unit(6, "Hormagaunts", 0, 10)]    # On sprue: last in the queue
    page = fresh(b, 390, "dark", owned); watch(page)
    read(page, NR)
    rows = page.evaluate("() => [...document.querySelectorAll('#review-list .review-row')].map(r => [r.querySelector('span').childNodes[0].textContent, r.querySelector('input[type=checkbox]').checked])")
    page.click("#review-list .review-row:nth-child(1) input[type=checkbox]")   # tick something, so "back as it was" means something
    ticks = page.evaluate("() => [...document.querySelectorAll('#review-list input[type=checkbox]')].map(i => i.checked)")
    before = page.evaluate("() => JSON.stringify(Object.entries(localStorage))")
    compare(page)
    check("totals line with some owned (LV3: models only)", page.inner_text("#review-summary").startswith("You have 28 of the ") and page.inner_text("#review-summary").endswith("models this list needs."), page.inner_text("#review-summary"))
    ready = group(page, "Ready")
    # LV3 (v228): Ready lists the models used that are at or past Done, so a part-owned name is Ready for the models it has (and Missing for the rest).
    check("Ready: owned models at or past Done, one row per name", ready == [["Broodlord", "1 model"], ["Gargoyles", "10 models"], ["Genestealers", "5 models"]], ready)
    stages = page.evaluate("() => [...document.querySelectorAll('#review-compare h4')].map(h => h.textContent)")
    check("Needs painting: grouped by stage, furthest along first", stages[:2] == ["Part painted", "Primed"] and len(stages) == 3, stages)
    paint = page.evaluate("() => [...document.querySelectorAll('#review-compare .cmp-group')].find(g => g.querySelector('h3').textContent === 'Needs painting').querySelectorAll('.cmp-row').length")   # LV2: found by its heading, the order changed
    check("Needs painting rows are the three unfinished units", paint == 3, paint)
    miss = group(page, "Missing")
    names = [n for n, _ in miss]
    check("same-name rows against one owned unit: one found, one missing", names.count("Broodlord") == 1 and names.count("Gargoyles") == 1, names)
    check("owning 5 of 20 (two rows of 10 add up) says 15 of 20", ["Genestealers", "15 of 20"] in miss and ["Genestealers", "5 models"] in ready, miss)
    check("a unit owned in full is not listed as missing", "Hormagaunts" not in names and "Hive Tyrant" not in names, names)
    check("a name with none owned shows its count", ["Neurotyrant", "1"] in miss and ["Gargoyles", "10 of 20"] in miss, miss)

    # copy missing as text
    page.evaluate("() => { window.__copied = null; navigator.clipboard.writeText = (t) => { window.__copied = t; return Promise.resolve(); }; }")
    page.click("#review-compare .cmp-copy")
    page.wait_for_timeout(150)
    text = page.evaluate("window.__copied") or ""
    lines = text.split("\n")
    check("Copy missing as text: one line per missing name, name and models missing", len(lines) == len(miss) and "Genestealers, 15" in lines and "Gargoyles, 10" in lines, lines)
    check("Copy missing as text has no points", not re.search(r"pts|points", text, re.I), text)

    # nothing changed, no Undo
    after = page.evaluate("() => JSON.stringify(Object.entries(localStorage))")
    check("Compare only changes nothing stored (collection, stages, counts)", before == after)
    check("no Undo toast", not page.is_visible("#toast-undo"))
    # back to Add: the review is as it was
    page.click('#review .mode-button[data-mode="add"]')
    page.wait_for_timeout(100)
    ticks2 = page.evaluate("() => [...document.querySelectorAll('#review-list input[type=checkbox]')].map(i => i.checked)")
    check("switching back brings the review back as it was", ticks2 == ticks and page.is_visible("#review-go") and page.is_visible("#review-list"), (ticks, ticks2))
    check("Compare view is gone again", not page.is_visible("#review-compare"))

    # other list formats compare too (same page: read a new list over this one)
    page.click("#review-cancel")
    read(page, APP)
    compare(page)
    check("Warhammer app list compares", page.inner_text("#review-summary").startswith("You have") and len(headings(page)) >= 2, headings(page))
    read(page, NR)
    compare(page)
    check("New Recruit list compares", "models this list needs." in page.inner_text("#review-summary"), page.inner_text("#review-summary"))
    check("no sideways scroll at 390 dark", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    # the same review from the Units tab
    page.click("#review-cancel")
    page.click('.tabs button[data-tab="units"]')
    paste_army_list(page)   # the + Add sheet's Paste army list row
    read(page, NR)
    compare(page)
    check("Units tab paste flow has Compare only too", page.is_visible("#units-import #review-compare") and len(group(page, "Missing")) > 0)
    page.click('#review .mode-button[data-mode="replace"]')
    page.wait_for_timeout(100)
    check("Replace still replaces everything with the list", page.inner_text("#review-go") == "Replace with 17 units" and page.is_visible("#review-go"), page.inner_text("#review-go"))
    page.click('#review .mode-button[data-mode="add"]')
    page.click("#review-all")
    page.click("#review-go")
    page.wait_for_timeout(300)
    check("Add still adds (6 owned + 17 new units after Tick all)", page.evaluate("JSON.parse(localStorage.getItem('mini-tracker-models')).length") == 23)
    page.close()

    # ---- layout: long list, both widths, light and dark ----
    for width, scheme in ((360, "light"), (360, "dark")):
        pg = fresh(b, width, scheme, owned[:5]); watch(pg)
        read(pg, LONG)
        compare(pg)
        n = len(group(pg, "Missing") or [])
        check(f"long list ({n} units) at {width} {scheme}: no sideways scroll", n >= 30 and pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), n)
        small = pg.evaluate("""() => [...document.querySelectorAll('#review-mode .mode-button:not(.hidden), #review-compare .cmp-copy, #review-cancel')]
            .map(e => e.getBoundingClientRect()).filter(r => r.height < 43.5 || r.width < 43.5).length""")
        check(f"tap targets 44 px or more at {width} {scheme}", small == 0, small)
        pg.close()

    check("no console errors", not errors, errors)
    b.close()

print("FAILED: " + ", ".join(failed) if failed else "All passed")
sys.exit(1 if failed else 0)
