# AS1 (v221): the + Add button on Models opens a sheet with three ways in (Add one unit, Paste army list, Import CSV) and Cancel.
# Checks the new behaviour only: the button's words, the sheet's contents, what each row does, the old buttons gone from the form,
# the four ways to close it (Cancel, dimmed area, Escape, phone Back), focus in and out, reduced motion, small and wide screens.
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

LIST = "Test List [100pts]\n\nCHARACTERS\nCaptain Aldo (90 pts)\n\nBATTLELINE\n10x Test Troopers (10 pts)\n"
SHEET = "#add-sheet"
def row(label): return SHEET + " .as-row >> text=" + label
def fresh(b, w=390, dark=False, **kw):
    ctx = b.new_context(viewport={"width": w, "height": 800}, color_scheme="dark" if dark else "light", service_workers="block", **kw)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(URL)
    page.wait_for_function("() => typeof settings === 'object'")
    page.evaluate("() => showTab('units')")
    return ctx, page
def opened(page): return page.locator(SHEET).count() == 1
def scroll_y(page): return page.evaluate("window.scrollY")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx, page = fresh(b)
    print("\n--- 1. The button and the sheet ---")
    check('the button says "+ Add"', page.inner_text("#toggle-add").strip() == "+ Add")
    page.click("#toggle-add")
    check("it opens the sheet and not the form", opened(page) and page.locator("#add-form.hidden").count() == 1)
    names = page.evaluate("() => [...document.querySelectorAll('#add-sheet button')].map(b => b.textContent.trim())")
    check("exactly three rows and Cancel", names == ["Add one unit", "Paste army list", "Import CSV", "Cancel"], names)
    check("heading and dialog markup", page.inner_text(SHEET + " h2") == "Add to your collection" and page.get_attribute(SHEET + " .as-sheet", "role") == "dialog"
          and page.get_attribute(SHEET + " .as-sheet", "aria-modal") == "true" and page.get_attribute(SHEET + " .as-sheet", "aria-labelledby") == "as-title")
    check("no second line of text: the sheet holds only the heading and the buttons",
          page.evaluate("() => [...document.querySelector('#add-sheet .as-sheet').children].every(e => e.tagName === 'H2' || e.tagName === 'BUTTON')"))
    check("rows are 48 px or taller, full width, each with an icon",
          page.evaluate("() => [...document.querySelectorAll('#add-sheet .as-row')].every(r => r.getBoundingClientRect().height >= 48 && r.querySelector('svg') && r.getBoundingClientRect().width > 300)"))
    check("the page behind does not scroll", page.evaluate("getComputedStyle(document.body).overflow") == "hidden")
    check("focus moved into the sheet", page.evaluate("() => !!document.activeElement.closest('#add-sheet')"))
    for i in range(6): page.keyboard.press("Tab")
    check("Tab stays inside the sheet", page.evaluate("() => !!document.activeElement.closest('#add-sheet')"))
    page.keyboard.press("Shift+Tab")
    check("Shift+Tab stays inside the sheet", page.evaluate("() => !!document.activeElement.closest('#add-sheet')"))

    print("\n--- 2. The four ways to close it ---")
    def closed_ok(label, y):
        check(label + ": sheet gone, page unmoved, scroll back, focus on + Add, form still shut",
              not opened(page) and page.evaluate("document.activeElement.id") == "toggle-add" and scroll_y(page) == y
              and page.locator("#add-form.hidden").count() == 1 and page.evaluate("document.body.style.overflow") == "")
    y = scroll_y(page)
    page.click(SHEET + " .as-cancel"); closed_ok("Cancel", y)
    page.click("#toggle-add"); page.mouse.click(10, 10); closed_ok("tapping the dimmed area", y)
    page.click("#toggle-add"); page.keyboard.press("Escape"); closed_ok("Escape", y)
    tab_before = page.evaluate("settings.tab")
    page.click("#toggle-add"); page.wait_for_timeout(100)
    page.go_back(); page.wait_for_timeout(200)
    closed_ok("phone Back", y)
    check("Back closed the sheet and did not leave the tab", page.evaluate("settings.tab") == tab_before == "units")

    print("\n--- 3. Add one unit ---")
    page.click("#toggle-add"); page.click(row("Add one unit"))
    check("the sheet closes and the same add form opens, with the cursor in the name box",
          not opened(page) and page.locator("#add-form.hidden").count() == 0 and page.evaluate("document.activeElement.id") == "name-input"
          and page.inner_text("#toggle-add").strip() == "Close" and page.locator("#stage-input").count() == 1)
    check("the old import buttons are gone from the form", page.locator("#add-form #add-wh, #add-form #add-csv, #add-import-buttons").count() == 0
          and "Adding a whole army" not in page.content())
    page.fill("#name-input", "Sheet Test Unit"); page.click("#add-form button[type=submit]")
    check("adding a unit still works end to end", page.evaluate("models.some(m => m.name === 'Sheet Test Unit')"))
    page.click("#toggle-add")
    check("with the form open, the button reads Close and shuts it (no sheet)", not opened(page) and page.locator("#add-form.hidden").count() == 1
          and page.inner_text("#toggle-add").strip() == "+ Add")

    print("\n--- 4. Paste army list and Import CSV ---")
    page.click("#toggle-add"); page.click(row("Paste army list"))
    check("Paste army list: sheet closes, the paste screen opens", not opened(page) and page.is_visible("#wh-text"))
    page.fill("#wh-text", LIST); page.click("#wh-read")
    page.wait_for_timeout(400)
    check("a pasted list still reaches the check step", page.evaluate("() => /Captain Aldo/.test(document.getElementById('units-import').innerText)"))
    ctx.close()

    ctx, page = fresh(b)
    path = os.path.join(tempfile.mkdtemp(), "t.csv")
    open(path, "w").write("name,game,faction,stage,count\nCsv Unit One,Test Game,Test Faction,0,3\n")
    page.click("#toggle-add")
    with page.expect_file_chooser() as chooser:
        page.click(row("Import CSV"))
    check("Import CSV: the sheet closes and the file picker opens", not opened(page))
    chooser.value.set_files(path); page.wait_for_timeout(500)
    check("a CSV file still reaches the check step", page.evaluate("() => /Csv Unit One/.test(document.getElementById('units-import').innerText)"))
    ctx.close()

    print("\n--- 5. Empty list buttons use the same functions ---")
    ctx, page = fresh(b)
    page.evaluate("() => { localStorage.setItem('mini-tracker-models', '[]'); }"); page.reload(); page.wait_for_function("() => typeof settings === 'object'"); page.evaluate("() => showTab('units')")
    check("a brand-new collection offers the paste and CSV buttons in its empty list", page.locator("#empty-wh").count() == 1 and page.locator("#empty-csv").count() == 1)
    page.click("#empty-wh")
    check("the empty list's Paste army list opens the same paste screen", page.is_visible("#wh-text") and not opened(page))
    ctx.close()

    print("\n--- 6. Reduce motion, screens, themes ---")
    ctx, page = fresh(b, reduced_motion="reduce")
    page.click("#toggle-add")
    check("reduce motion: no slide", page.evaluate("getComputedStyle(document.querySelector('#add-sheet .as-sheet')).animationName") == "none")
    ctx.close()
    ctx, page = fresh(b)
    page.click("#toggle-add")
    check("normal motion: the sheet slides", page.evaluate("getComputedStyle(document.querySelector('#add-sheet .as-sheet')).animationName") == "fs-rise")
    ctx.close()
    for w, dark in ((360, False), (360, True), (390, False), (390, True), (1280, False)):
        ctx, page = fresh(b, w, dark)
        page.click("#toggle-add"); page.wait_for_timeout(500)
        info = page.evaluate("""() => { const s = document.querySelector('#add-sheet .as-sheet').getBoundingClientRect(), vw = innerWidth;
            return { fits: s.left >= 0 && s.right <= vw, wide: s.width, sideways: document.documentElement.scrollWidth > vw,
                     tall: [...document.querySelectorAll('#add-sheet button')].every(x => x.getBoundingClientRect().height >= 44),
                     bottom: Math.round(innerHeight - s.bottom) }; }""")
        check(f"{w}px {'dark' if dark else 'light'}: fits, no sideways scroll, every tap target 44 px or more", info["fits"] and not info["sideways"] and info["tall"], info)
        if w == 1280: check("wide screen: panel about 480 px at the bottom, like the other sheets", info["wide"] <= 480 and info["bottom"] == 0, info)
        page.screenshot(path=os.path.join(tempfile.gettempdir(), f"as1_{w}_{'dark' if dark else 'light'}.png"))
        ctx.close()
    check("no console or page errors", not errors, errors)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
