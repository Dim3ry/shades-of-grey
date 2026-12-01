"""GR1 tests for Minifolio: Brushes, and typing your own item, in Shopping > Gear > + Add gear (new behaviour only).

1. A Brushes group with the eight generic brush types (no brands); Guides data untouched.
2. Typing offers Add "<text>" to shopping list; empty text offers nothing; 60 character cap; Undo; same name in other capitals says it is on the list;
   a listed type typed in other capitals uses the listed type's name.
3. An own item behaves like other Gear: tab count, basket, Bought, Add back, Remove, Undo, Copy as text, Find links (hidden with Show shop links off).
4. Backup, restore and reload keep it; an old backup with no gear still restores.
5. Hostile text (HTML) is only ever shown as text.
6. 390, 360 and 320 px, light and dark, all four looks: no sideways scroll, controls 44 px or more.
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys, json
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t

load, no_sideways = t.load, t.no_sideways
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

SETTINGS = {"tab": "dashboard", "examplesChecked": True}
BRUSHES = ["base brush", "layer brush", "detail brush", "drybrush", "makeup brush for drybrushing", "wash brush", "basing brush", "old brush for glue and texture"]

def gear(page):
    return page.evaluate("() => gearList()")

def tabs(page):
    return [b.inner_text().strip() for b in page.locator("#shop-seg > button").all()]

def open_add(page):
    page.click("#basket-button")
    page.wait_for_function("() => settings.tab === 'shopping'")
    page.click('#shop-seg [data-stab="gear"]')
    page.click("#shop-add-btn")

def own_row(page):
    return page.locator("#shop-add-slot .shop-add-own")

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.on("dialog", lambda d: (errors.append("dialog: " + d.message), d.dismiss()))

        print("\n--- 1. Brushes ---")
        load(page, settings=SETTINGS)
        open_add(page)
        head = page.locator("#shop-add-slot .shop-add-group", has_text="Brushes")
        check("a Brushes group is in the list", head.count() == 1)
        names = page.evaluate("""() => { const out = []; let on = false;
            for (const li of document.querySelectorAll('#shop-add-slot .shop-add-results > li')) {
              if (li.classList.contains('shop-add-group')) on = li.textContent === 'Brushes';
              else if (on) out.push(li.dataset.gear); } return out; }""")
        check("it holds the eight generic brush types", names == BRUSHES, names)
        check("the Guides data has no Brushes entry", page.evaluate("() => !('Brushes' in WHERE_TO_BUY) && Object.values(WHERE_TO_BUY).every(v => !v.types.includes('base brush'))"))
        page.fill(".shop-add-search", "drybrush")
        page.locator("#shop-add-slot .shop-add-item:not(.shop-add-own)", has_text="Drybrush").first.get_by_role("button", name="Add to shopping list").click()
        page.wait_for_timeout(150)
        check("a brush type adds like other Gear", [g["id"] for g in gear(page)] == ["drybrush"] and gear(page)[0].get("from") == "Shopping", gear(page))

        print("\n--- 2. Your own item ---")
        page.fill(".shop-add-search", "")
        check("empty text offers no own row", own_row(page).count() == 0)
        page.fill(".shop-add-search", "   ")
        check("spaces only offer no own row", own_row(page).count() == 0)
        page.fill(".shop-add-search", "  Sponge for chipping ")
        btn = own_row(page).get_by_role("button")
        check("typed text is offered, trimmed", btn.inner_text() == 'Add "Sponge for chipping" to shopping list', btn.inner_text())
        btn.click()
        page.wait_for_timeout(150)
        g = [x for x in gear(page) if x["id"] == "sponge for chipping"]
        check("Add makes one Gear item from Shopping, tab count follows", len(g) == 1 and g[0] == {"id": "sponge for chipping", "name": "Sponge for chipping", "from": "Shopping"} and tabs(page)[1] == "Gear (2)", (g, tabs(page)))
        check("the row says On your shopping list", "On your shopping list" in own_row(page).inner_text())
        page.fill(".shop-add-search", "SPONGE FOR CHIPPING")
        check("same name in other capitals counts as the same item", "On your shopping list" in own_row(page).inner_text() and own_row(page).get_by_role("button").count() == 0)
        page.click("#toast-undo")
        page.wait_for_timeout(200)
        check("Undo takes it off and the own row offers Add again", not any(x["id"] == "sponge for chipping" for x in gear(page)) and own_row(page).get_by_role("button").count() == 1, gear(page))
        page.fill(".shop-add-search", "x" * 80)
        page.wait_for_timeout(100)
        check("the box holds at most 60 characters", page.evaluate("() => document.querySelector('.shop-add-search').value.length") <= 60)
        page.evaluate("() => addGear('y'.repeat(90), 'Shopping')")
        check("addGear cuts a long name to 60", any(len(x["name"]) == 60 for x in gear(page)))
        page.evaluate("() => { removeGear(gearList().find(x => x.name.length === 60).id); }")
        page.fill(".shop-add-search", "WET PALETTE")
        own_row(page).get_by_role("button").click()
        page.wait_for_timeout(150)
        check("a listed type typed in other capitals uses the listed type, not a second copy",
              [x["name"] for x in gear(page) if x["id"] == "wet palette"] == ["wet palette"] and len([x for x in gear(page) if x["id"] == "wet palette"]) == 1, gear(page))
        page.click("#toast-undo")
        page.wait_for_timeout(150)

        print("\n--- 3. Behaves like other Gear ---")
        page.fill(".shop-add-search", "Chipping sponge")
        own_row(page).get_by_role("button").click()
        page.wait_for_timeout(150)
        page.keyboard.press("Escape")
        basket = page.evaluate("() => document.querySelector('#basket-button').textContent.trim()")
        check("the Shopping badge counts it", str(page.evaluate("() => shoppingItems().length + gearItems().length")) in basket, (basket, gear(page)))
        row = page.locator("#shop-gear-panel .shop-gear-item", has_text="Chipping sponge")
        check("it has a tick, Remove and a Find link", row.locator(".shop-tick").count() == 1 and row.locator(".shop-remove").count() == 1 and row.locator("a").count() >= 1)
        text = page.evaluate("() => shoppingText(shoppingItems())")
        check("Copy as text lists it under Gear", "- Chipping sponge" in text, text)
        page.evaluate("() => { settings.hideShopLinks = true; saveSettings(); renderShopping(); }")
        check("with Show shop links off its links go", page.locator("#shop-gear-panel .shop-gear-item", has_text="Chipping sponge").locator("a").count() == 0)
        page.evaluate("() => { settings.hideShopLinks = false; saveSettings(); renderShopping(); }")
        row.locator(".shop-tick").click()
        page.wait_for_timeout(900)
        check("the tick moves it to Bought", [x.get("bought") for x in gear(page) if x["id"] == "chipping sponge"] == [True])
        page.click("#toast-undo")
        page.wait_for_timeout(200)
        check("Undo puts it back", [x.get("bought") for x in gear(page) if x["id"] == "chipping sponge"] == [None])
        row.locator(".shop-tick").click()
        page.wait_for_timeout(900)
        page.click("#shop-gear-panel .shop-bought-head")
        page.locator("#shop-gear-panel .shop-bought-list .shop-gear-item", has_text="Chipping sponge").locator(".shop-addback").click()
        page.wait_for_timeout(200)
        check("Add back works", [x.get("bought") for x in gear(page) if x["id"] == "chipping sponge"] == [None])
        page.locator("#shop-gear-panel .shop-gear-item", has_text="Chipping sponge").locator(".shop-remove").click()
        page.wait_for_timeout(200)
        check("Remove deletes it", not any(x["id"] == "chipping sponge" for x in gear(page)))
        page.click("#toast-undo")
        page.wait_for_timeout(200)
        check("Undo brings it back", any(x["id"] == "chipping sponge" for x in gear(page)))

        print("\n--- 4. Backup, restore, reload ---")
        page.reload()
        page.wait_for_timeout(500)
        check("it survives a reload", any(x["id"] == "chipping sponge" for x in page.evaluate("() => JSON.parse(localStorage.getItem('shades-of-grey-recipes')).gear || []")))
        cleaned = page.evaluate("""() => { const b = JSON.parse(localStorage.getItem('shades-of-grey-recipes')); return cleanRecipeBook(JSON.parse(JSON.stringify(b))).gear.map(g => g.id); }""")
        check("cleaning the book (load and restore) keeps own items", "chipping sponge" in cleaned and "drybrush" in cleaned, cleaned)
        old = page.evaluate("() => cleanRecipeBook({ parts: ['Whole model'], techniques: ['Layer'], paints: [], recipes: [], schemes: [], shorthand: {}, v15: true })")
        check("an old backup with no gear cleans fine", "gear" not in old)

        print("\n--- 5. Hostile text ---")
        evil = '<img src=x onerror="window.pwn=1"><b>bold</b>'
        open_add(page)
        page.fill(".shop-add-search", evil[:60])
        shown = own_row(page).inner_text()
        check("the offered row shows the typed text as text", "<img" in shown and own_row(page).locator("img, b").count() == 0, shown)
        own_row(page).get_by_role("button").click()
        page.wait_for_timeout(200)
        page.keyboard.press("Escape")
        check("the Gear row shows it as text, nothing runs", page.locator("#shop-gear-panel img, #shop-gear-panel .shop-gear-item b").count() == 0
              and page.evaluate("() => window.pwn") is None and "<img" in page.inner_text("#shop-gear-panel"))
        check("Copy as text keeps it as text", "<img" in page.evaluate("() => shoppingText(shoppingItems())"))
        check("no page errors or pop-ups", not errors, errors)
        ctx.close()

        print("\n--- 6. Sizes and looks ---")
        for width, height in ((390, 844), (360, 640), (320, 640)):
            for scheme in ("dark", "light"):
                c = browser.new_context(viewport={"width": width, "height": height}, service_workers="block", reduced_motion="reduce", color_scheme=scheme)
                pg = c.new_page()
                pg.on("pageerror", lambda x: errors.append(str(x)))
                load(pg, settings=SETTINGS)
                open_add(pg)
                looks = ("classic", "forge", "parchment", "bench") if (width, scheme) == (390, "dark") or (width, scheme) == (360, "light") else ("classic",)
                for look in looks:
                    pg.evaluate("([th, m]) => { Object.assign(settings, { theme: th, appearance: m }); applyPalette(settings.palette); }", [look, scheme])
                    pg.fill(".shop-add-search", "A very long own item name to wrap on a narrow phone screen ok")
                    pg.wait_for_timeout(120)
                    small = pg.evaluate("""() => [...document.querySelectorAll('#view-shopping button, #view-shopping input:not([type=checkbox])')]
                        .filter(e => e.offsetParent && e.getBoundingClientRect().height < 43.5).map(e => e.tagName + '.' + e.className)""")
                    check(f"{width} px {scheme} {look}: no sideways scroll, no control under 44 px", no_sideways(pg) and not small, (no_sideways(pg), small))
                c.close()
        browser.close()

    check("no page errors in the size runs", not errors, errors)
    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)

if __name__ == "__main__":
    main()
