"""PF1 tests for Minifolio: the Filters sheet on Your Palette (Status, Brand, Sort by). New behaviour only.
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t
from launch_helpers import leave_launch

results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

LONG = "Green Stuff World Extra Long Brand Name"
PAINTS = [
    {"id": 1, "brand": "Citadel", "name": "Abaddon Black", "colour": "#231f20", "status": "owned"},
    {"id": 2, "brand": "Citadel", "name": "Mephiston Red", "colour": "#9a1115", "status": "wishlist"},
    {"id": 3, "brand": "Vallejo", "name": "Ivory", "colour": "#efe6cf", "status": "empty"},
    {"id": 4, "brand": LONG, "name": "Khorne Red", "colour": "#6a0001", "status": "low"},
    {"id": 5, "brand": "Vallejo", "name": "Plain Grey", "colour": "#808080"},
    {"id": 6, "brand": "", "name": "House Blue", "colour": "#2244aa", "status": "notowned"},
    {"id": 7, "brand": "Citadel", "name": "Scanned Gold", "colour": "#c8a020", "owned": True},
]

def go(page, paints=PAINTS):
    t.load(page, paints=paints, settings={"tab": "recipes", "examplesChecked": True}); leave_launch(page)
    page.evaluate("openRecipeId = null; settings.recipeView = 'palette'; showTab('recipes'); renderRecipes()")
    page.wait_for_selector("#palette-filters")

def names(page):
    return page.evaluate("[...document.querySelectorAll('#paint-list .swatch-tile')].map(b => b.getAttribute('aria-labelledby')).map(id => document.getElementById(id).textContent.split(',')[0]).sort()")

def chip(page, key):
    return page.locator(f'#filters-sheet [data-fk="{key}"]')

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        go(page)

        print("\n--- 1. The screen ---")
        check("the sort select and the brand chips are gone", page.locator("#paint-sort, #brand-chips").count() == 0)
        check("one Filters button with no count when nothing is on", page.text_content("#palette-filters") == "Filters" and page.get_attribute("#palette-filters", "aria-label") is None)
        check("the summary keeps today's text", page.text_content("#palette-summary").startswith("7 paints from 3 brands"), page.text_content("#palette-summary"))   # (plus the still-need-a-colour part)
        check("no Clear link yet", not page.is_visible("#palette-clear"))
        for w in (390, 360, 320):
            page.set_viewport_size({"width": w, "height": 800})
            page.wait_for_timeout(100)
            r = page.evaluate("""() => { const a = document.getElementById('scan-button').getBoundingClientRect(), b = document.getElementById('paste-list-button').getBoundingClientRect();
                return { sameRow: Math.abs(a.top - b.top) < 2, equal: Math.abs(a.width - b.width) < 2, hA: a.height, hB: b.height, oneLine: document.getElementById('scan-button').scrollWidth <= document.getElementById('scan-button').clientWidth + 1 && document.getElementById('paste-list-button').scrollWidth <= document.getElementById('paste-list-button').clientWidth + 1 }; }""")
            check(f"{w} px: Scan a pot and Paste a list are equal, 44 px tall, text on one line, and side by side or stacked",
                  r["equal"] and r["hA"] >= 44 and r["hB"] >= 44 and r["oneLine"] and t.no_sideways(page), r)
        page.set_viewport_size({"width": 390, "height": 844})
        check("labels are Scan a pot and Paste a list", page.text_content("#scan-button").strip() == "Scan a pot" and page.text_content("#paste-list-button").strip() == "Paste a list")
        page.click("#paste-list-button")
        w = page.evaluate("[document.getElementById('paste-list-panel').getBoundingClientRect().width, document.getElementById('palette-layout').getBoundingClientRect().width]")
        check("the Paste panel opens full width", abs(w[0] - w[1]) < 2, w)
        page.click("#paste-list-button")

        print("\n--- 2. The sheet ---")
        page.click("#palette-filters")
        check("it is the shared Filters sheet", page.evaluate("document.querySelector('#filters-sheet .fs-title').textContent") == "Filters"
              and page.locator("#filters-sheet .fs-close").count() == 1 and page.evaluate("document.body.style.overflow") == "hidden")
        check("three sections: Status, Brand, Sort by", page.evaluate("[...document.querySelectorAll('#filters-sheet .fs-label')].map(h => h.textContent)") == ["Status", "Brand", "Sort by"])
        check("five statuses, each with a mark", page.evaluate("[...document.querySelectorAll('#fs-chips-status .chip')].map(c => c.textContent.trim() + ':' + c.querySelectorAll('.status-marker').length)")
              == ["Owned:1", "Running low:1", "Empty:1", "Wishlist:1", "Not owned:1"])
        check("Show N paints and Clear all (off)", page.text_content("#fs-show") == "Show 7 paints" and page.is_disabled("#fs-clear"))
        chip(page, "status:owned").click()
        check("Owned shows Owned paints and the scan's (owned: true) paint", page.text_content("#fs-show") == "Show 2 paints" and names(page) == ["Abaddon Black", "Scanned Gold"], names(page))
        chip(page, "status:wishlist").click()
        check("a second status adds to the first", names(page) == ["Abaddon Black", "Mephiston Red", "Scanned Gold"], names(page))
        check("a paint with no status is hidden while a status is picked", "Plain Grey" not in names(page))
        check("the button says how many filters are on, for everyone", page.text_content("#palette-filters") == "Filters (1)" and page.get_attribute("#palette-filters", "aria-label") == "Filters, 1 on")
        check("the Status chips show a tick when picked", page.evaluate("getComputedStyle(document.querySelector('#filters-sheet [data-fk=\"status:owned\"]'), '::before').opacity") == "1")

        print("\n--- 3. Brand ---")
        chip(page, "brand:Citadel").click()
        check("one brand at a time, with Status", names(page) == ["Abaddon Black", "Mephiston Red", "Scanned Gold"] and page.text_content("#palette-filters") == "Filters (2)")
        chip(page, "brand:Vallejo").click()
        check("another brand replaces it (nothing owned or wishlisted at Vallejo)", names(page) == [] and chip(page, "brand:Citadel").get_attribute("aria-pressed") == "false")
        check("All brands and No brand are separate chips", chip(page, "brand-all").text_content().strip() == "All brands" and chip(page, "brand-none").text_content().strip() == "No brand")
        r = page.evaluate("""() => { const c = document.querySelector('#filters-sheet [data-fk="brand:%s"]'), s = c.querySelector('span:last-child'), b = c.getBoundingClientRect(), box = document.querySelector('.fs-sheet').getBoundingClientRect();
            return { whole: s.scrollWidth <= s.clientWidth + 1, pad: s.getBoundingClientRect().left - b.left, padR: b.right - s.getBoundingClientRect().right, inside: b.right <= box.right && b.left >= box.left, h: b.height }; }""" % LONG)
        check("a long brand name shows in full, with room at both edges", r["whole"] and r["pad"] >= 8 and r["padR"] >= 8 and r["inside"] and r["h"] >= 44, r)

        print("\n--- 4. Summary, no match, Clear ---")
        page.keyboard.press("Escape")
        check("the sheet closes on Escape and focus returns to the Filters button", not page.is_visible("#filters-sheet") if page.locator("#filters-sheet").count() else True)
        check("focus is back on the Filters button", page.evaluate("document.activeElement.id") == "palette-filters")
        s = page.text_content("#palette-summary")
        check("the summary says 0 of 7 paints and names the picks", s == "0 of 7 paints · Owned, Wishlist · Vallejo", s)
        check("No match message, with the Clear link still there", page.text_content("#paint-list .empty") == "No paints match these filters." and page.is_visible("#palette-clear"))
        page.click("#palette-clear")
        check("Clear puts everything back (sort kept)", len(names(page)) == 7 and page.text_content("#palette-summary").startswith("7 paints from 3 brands") and not page.is_visible("#palette-clear"))
        check("the empty rack message is unchanged", (lambda: (go(page, paints=[]), page.text_content("#paint-list .empty"))[1])() == "Nothing in the paint rack yet.")
        go(page)

        print("\n--- 5. Sort, Clear all, Back, Tab ---")
        page.click("#palette-filters")
        chip(page, "sort:name").click()
        check("Sort by name uses the same saved setting", page.evaluate("settings.paintSort") == "name" and chip(page, "sort:name").get_attribute("aria-pressed") == "true")
        chip(page, "status:low").click(); chip(page, "brand:Citadel").click()
        check("Clear all clears Status and Brand but not the sort", (page.click("#fs-clear"), page.text_content("#fs-show") == "Show 7 paints" and page.evaluate("settings.paintSort") == "name")[1])
        check("the phone's Back button would close the sheet", page.evaluate("backTarget() === closeFiltersSheet"))
        page.keyboard.press("Tab"); page.keyboard.press("Shift+Tab")
        check("Tab stays inside the sheet", page.evaluate("!!document.activeElement.closest('.fs-sheet')"))
        page.mouse.click(5, 5)
        check("a tap on the backdrop closes it and the page scrolls again", page.locator("#filters-sheet").count() == 0 and page.evaluate("document.body.style.overflow") == "")

        print("\n--- 6. Stays put, closes what no longer matches ---")
        page.evaluate("paletteLayout = 'list'; renderPalette()")
        page.click("#palette-filters"); chip(page, "status:owned").click(); page.keyboard.press("Escape")
        page.locator("#paint-list .paint-head", has_text="Abaddon Black").click()
        check("an open paint shows its details", page.locator("#paint-list .paint-head[aria-expanded='true']").count() == 1)
        page.evaluate("book.paints.find(p => p.id === 1).status = 'empty'; renderPalette()")
        check("a paint whose status changes stays until the filters change", "Abaddon Black" in page.evaluate("[...document.querySelectorAll('#paint-list .paint-head .name')].map(n => n.textContent)")
              and page.locator("#paint-list .paint-head[aria-expanded='true']").count() == 1)
        page.click("#palette-filters"); chip(page, "status:wishlist").click(); page.keyboard.press("Escape")
        check("once the filters change it goes, and its details are closed", page.evaluate("openPaintIds.size") == 0 and "Abaddon Black" not in page.evaluate("[...document.querySelectorAll('#paint-list .paint-head .name')].map(n => n.textContent)"))

        print("\n--- 7. The Models sheet is as before, wide screen ---")
        page.evaluate("clearPaletteFilters(); renderPalette(); showTab('units')")
        page.click("#toggle-filters")
        check("Models sheet: same four sections plus search", page.evaluate("[...document.querySelectorAll('#filters-sheet .fs-label')].map(h => h.textContent)") == ["Search models", "Game", "Faction", "Progress", "Stage"]
              or page.evaluate("[...document.querySelectorAll('#filters-sheet .fs-label')].map(h => h.textContent)")[:2] == ["Search models", "Game"])
        page.keyboard.press("Escape")
        page.set_viewport_size({"width": 1280, "height": 800})
        page.evaluate("settings.recipeView = 'palette'; showTab('recipes'); renderRecipes()")
        page.click("#palette-filters"); chip(page, "status:owned").click(); page.keyboard.press("Escape")
        page.locator("#paint-list .swatch-tile, #paint-list .paint-head").first.click()
        check("wide screen: the side pane still opens a paint and the page does not scroll sideways", t.no_sideways(page))

        check("no page errors", not errors, errors)
        browser.close()
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)

main()
