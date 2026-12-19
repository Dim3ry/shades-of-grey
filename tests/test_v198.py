# CAT1 (v198): the optional unit category and the labelled model count box.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from common import toggle_add, paste_army_list, import_csv_button

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok: failed.append(name)

LIST = """Test list (100 points)
Orks
Strike Force (2000 points)

CHARACTERS

Warboss (75 points)
  • 1x Power klaw

BATTLELINE

Boyz (85 points)
  • 10x Boy

OTHER DATASHEETS

Deff Dread (100 points)
  • 1x Claw
"""

with sync_playwright() as p:
    b = p.chromium.launch()
    errors, dialogs = [], []
    for width, scheme in ((390, "dark"), (360, "light")):
        page = b.new_page(viewport={"width": width, "height": 800}, color_scheme=scheme, service_workers="block")
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
        page.goto(URL)
        page.evaluate("() => { models = []; save(); }")
        page.evaluate("() => showTab('units')"); toggle_add(page)
        label = page.evaluate("() => document.getElementById('count-input').labels[0].textContent.trim()")
        check(f"{width}: count box is labelled", label.startswith("Number of models"))
        boxes = page.evaluate("() => ['count-input','category-input'].map(i => { const r = document.getElementById(i).getBoundingClientRect(); return [r.height, r.right]; })")
        check(f"{width}: both boxes are 44 px and fit", all(h >= 44 and right <= width for h, right in boxes))
        check(f"{width}: no sideways scroll", page.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
        if width == 360: page.close(); continue

        add = """([name, cat]) => { document.getElementById('name-input').value = name;
                 document.getElementById('category-input').value = cat;
                 document.getElementById('add-form').requestSubmit(); }"""
        page.evaluate(add, ["Warboss", "Characters"])
        page.evaluate(add, ["Warboss", ""])
        state = page.evaluate("() => models.map(m => [m.copy, m.category || null])")
        check("category saved only when typed, units still numbered", state == [[1, "Characters"], [2, None]])
        check("category box cleared after adding", page.input_value("#category-input") == "")
        check("card shows the category", "Characters" in page.inner_text("#view-units"))
        page.evaluate("() => { filters.category = 'Characters'; render(); }")
        check("filter keeps only that category", page.evaluate("() => models.filter(isVisible).length") == 1)
        page.evaluate("() => { clearFilters(); filters.search = 'charact'; render(); }")
        check("search finds by category", page.evaluate("() => models.filter(isVisible).length") == 1)
        got = page.evaluate("() => sortUnits(models.slice()).length && (settings.unitSort = {mode:'custom', levels:[{f:'category', rev:false}]}, sortUnits(models.slice()).map(m => m.category || ''))")
        check("sort by category puts blanks last", got == ["Characters", ""])
        cats = page.evaluate("t => parseWarhammerList(t).units.map(u => u.category || '')", LIST)
        check("army list headings fill the category", cats == ["Characters", "Battleline", ""])
        # Paste -> Read list -> Import: the category must land on the saved units.
        page.evaluate("() => { models = []; save(); }")
        page.evaluate("() => { showTab('units'); }")
        if not page.is_visible("#add-wh"):        paste_army_list(page); page.wait_for_timeout(150)
        page.fill("#wh-text", LIST); page.click("#wh-read"); page.wait_for_timeout(150)
        page.click("#review-go"); page.wait_for_timeout(300)
        got = page.evaluate("() => models.map(m => [m.name, m.category || null])")
        check("pasted list: headings land as categories on the added units",
              ["Warboss", "Characters"] in got and ["Boyz", "Battleline"] in got)
        rows = page.evaluate("() => csvToUnits([['name','category'], ['Boyz','Battleline']]).units.map(u => u.category)")
        check("CSV reads a category column", rows == ["Battleline"])
        kept = page.evaluate("() => cleanModels([{name:'A', category:'  Elites '}, {name:'B', category:7}]).map(m => m.category || null)")
        check("saved data is tidied", kept == ["Elites", None])
        page.close()
    check("no page errors", not errors)
    check("no browser pop-ups", not dialogs)
    b.close()
if errors: print(errors)
sys.exit(1 if failed else 0)
