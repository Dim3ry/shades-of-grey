# TR4 (v223): each step of "Show me around" shows the real screen and rings what is on it.
# Checks the new behaviour only: Models step 1 rings only + Add; step 2 rings the first unit card's stage button (and is left out, with the count
# reading "of 4", when no unit shows); steps 3 and 4 ring a drawn copy of the + Add sheet (three rows, then only "Paste army list"), which cannot be
# tapped and opens no real sheet; step 5 shows the Wishlist side and rings its + Add model button and list; every Models step names its side (Back
# from the Wishlist step lands on the Models side); each Painting step really switches the Painting tab (Recipes, Colour, Palette, Guides) and rings
# its content, with the tab row too when both fit beside the card; Done, Skip all and the phone's Back put back the Models side, the open unit card, the
# Painting tab and the Guides state, and nothing saved changes.
# The word-for-word list of all 20 steps, and the sizes, themes and Back / Skip section across sections, stay in test_v217_tr2b.py and test_v216_tr2a.py.
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed, errors, dialogs = [], [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

SAVED = "() => JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))"
RING_DONE = "() => typeof settings === 'object' && !document.body.classList.contains('ring-loading') && !document.querySelector('.mo-load')"
IS_AT = "([t, c]) => document.getElementById('tour-title').textContent === t && document.getElementById('tour-count').textContent === c"
# Where things are, against the ring: has(sel) = the top middle of the element is inside the ring; whole(sel) = all of it is; shows(sel) = it is on screen.
LOOK = """() => {
    const ring = document.querySelector('#tour .tour-ring').getBoundingClientRect(), card = document.querySelector('#tour .tour-card').getBoundingClientRect();
    const rect = (s) => { const el = document.querySelector(s); return el && el.getBoundingClientRect(); };
    const has = (s) => { const r = rect(s); if (!r) return false; const x = r.left + r.width / 2, y = r.top + Math.min(10, r.height / 2);
        return x >= ring.left && x <= ring.right && y >= ring.top && y <= ring.bottom; };
    const whole = (s) => { const r = rect(s); return !!r && r.left >= ring.left - 1 && r.right <= ring.right + 1 && r.top >= ring.top - 1 && r.bottom <= ring.bottom + 1; };
    const shows = (s) => { const el = document.querySelector(s); return !!el && el.getClientRects().length > 0 && !el.closest('.hidden'); };
    const seg = rect('#recipe-seg'), card2 = card.height + 12 + 16;
    return { has: Object.fromEntries(['#toggle-add', '#toggle-select', '#toggle-sort', 'li.unit .up-button', '.tour-pic', '.tour-pic [data-row="add"]', '.tour-pic [data-row="paste"]',
                 '.tour-pic [data-row="csv"]', '#wish-add', '#wish-list', '#recipe-seg', '#recipe-home', '#colourlab-view', '#palette-view', '#guides-view',
                 '.tabs button[data-tab="recipes"]'].map(s => [s, has(s)])),
             whole: { pic: whole('.tour-pic'), add: whole('#toggle-add'), paste: whole('.tour-pic [data-row="paste"]') },
             ring: [ring.width, ring.height], shows: { palette: shows('#palette-view'), guides: shows('#guides-view'), lab: shows('#colourlab-view'), home: shows('#recipe-home'),
                 wish: shows('#wish-view'), add: shows('#toggle-add'), up: shows('li.unit .up-button') },
             overlap: !(card.bottom <= ring.top || card.top >= ring.bottom || card.right <= ring.left || card.left >= ring.right),
             vw: document.documentElement.clientWidth, vh: innerHeight, wish: wishMode, view: settings.recipeView || null,
             selected: [...document.querySelectorAll('#recipe-seg button')].filter(b => b.getAttribute('aria-selected') === 'true').map(b => b.dataset.view),
             segHeight: seg && seg.height, card: card2 };
}"""
FIT = """() => { const a = document.querySelector('#recipe-seg').getBoundingClientRect(), b = [...document.querySelectorAll('#recipe-home, #colourlab-view, #palette-view, #guides-view')]
    .find(e => e.getClientRects().length && !e.closest('.hidden')).getBoundingClientRect(), card = document.querySelector('#tour .tour-card').getBoundingClientRect();
    const tall = Math.max(a.bottom, b.bottom) - Math.min(a.top, b.top) + 12; return tall + card.height + 12 + 16 <= innerHeight; }"""

def new_page(b, w=390, h=844, scheme="dark", motion="reduce", seed=None):
    page = b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion=motion, service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    if seed: page.add_init_script(seed)
    return page

def at(page, title, count):
    page.wait_for_function(IS_AT, arg=[title, count])
    page.wait_for_timeout(120)
    return page.evaluate(LOOK)

def next_(page, n=1):
    for _ in range(n): page.click("#tour-next")

def gone(page):
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")

NO_UNITS = """(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear();
    localStorage.setItem('mini-tracker-models', '[]');
    localStorage.setItem('shades-of-grey-recipes', JSON.stringify({ recipes: [], paints: [], schemes: [] }));
    localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'help', examplesChecked: true, recipeExamplesChecked: true, tourAsked: true }));
    sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();"""

with sync_playwright() as p:
    b = p.chromium.launch()

    print("\n--- 1. 390 x 844 dark: the five Models steps ---")
    page = new_page(b)
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.wait_for_selector("#tour-offer")
    before = page.evaluate(SAVED)
    page.click("#tour-offer >> text=Start")
    s = at(page, "Models", "1 of 5")
    check("step 1 says 'Add your units here.' and rings only + Add (not Select or Sort)",
          page.inner_text("#tour-line") == "Add your units here." and s["whole"]["add"] and not s["has"]["#toggle-select"] and not s["has"]["#toggle-sort"], s)
    next_(page)
    s = at(page, "Models", "2 of 5")
    check("step 2 says 'Move a unit up a stage as you paint.' and rings the stage button of the first unit card, on screen, nothing bigger",
          page.inner_text("#tour-line") == "Move a unit up a stage as you paint." and s["has"]["li.unit .up-button"] and s["shows"]["up"]
          and s["ring"][0] < 120 and s["ring"][1] < 120 and not s["overlap"], s)
    check("the stage button is on the first unit card showing",
          page.evaluate("() => document.querySelector('li.unit .up-button').closest('li.unit') === document.querySelector('#view-units li.unit')"))
    next_(page)
    s = at(page, "Models", "3 of 5")
    pic = page.evaluate("""() => { const el = document.querySelector('.tour-pic'), r = el.querySelector('[data-row="paste"]').getBoundingClientRect();
        const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return { rows: [...el.querySelectorAll('.as-row')].map(x => x.textContent), paths: [...el.querySelectorAll('.as-row path')].map(x => x.getAttribute('d')),
                 title: (el.querySelector('.as-title') || {}).textContent, inert: el.inert, hidden: el.getAttribute('aria-hidden'), pointer: getComputedStyle(el).pointerEvents,
                 noPress: el.querySelectorAll('button, a, input, textarea, select, [tabindex], [role=button]').length === 0,
                 hitIsTour: !!hit && hit.closest('#tour') !== null && !el.contains(hit), realOpen: !!document.getElementById('add-sheet') || addSheet !== null,
                 onModels: !views.units.classList.contains('hidden') }; }""")
    check("step 3 (Import) rings the whole picture of the + Add sheet: its title and three rows",
          s["whole"]["pic"] and pic["rows"] == ["Add one unit", "Paste army list", "Import CSV"] and pic["title"] == "Add to your collection", [s["whole"], pic])
    check("it is only a picture: inert, hidden from screen readers, no button, link or box in it, a tap on it reaches the tour's layer, and no real sheet is open",
          pic["inert"] and pic["hidden"] == "true" and pic["noPress"] and pic["pointer"] == "none" and pic["hitIsTour"] and not pic["realOpen"] and pic["onModels"], pic)
    r = page.evaluate("() => { const r = document.querySelector('.tour-pic [data-row=\"paste\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
    page.mouse.click(r[0], r[1])
    page.keyboard.press("Enter")
    page.wait_for_timeout(150)
    check("tapping its rows opens no sheet, no paste page and no form, changes nothing saved, and the tour stays on the step",
          page.evaluate("() => !document.getElementById('add-sheet') && addSheet === null && !document.querySelector('.fs-backdrop') && !views.units.classList.contains('hidden')")
          and page.evaluate(SAVED) == before and page.evaluate("() => document.getElementById('tour-count').textContent") == "3 of 5")
    next_(page)
    s = at(page, "Models", "4 of 5")
    check("step 4 (Compare) rings only the 'Paste army list' row of the picture, keeping its words",
          page.inner_text("#tour-line") == "Paste a list to see what is ready, what needs painting and what is missing." and s["has"][".tour-pic [data-row=\"paste\"]"]
          and not s["has"][".tour-pic [data-row=\"add\"]"] and not s["has"][".tour-pic [data-row=\"csv\"]"] and s["whole"]["paste"], s)
    next_(page)
    s = at(page, "Models", "5 of 5")
    check("step 5 shows the Wishlist side and rings its + Add model button and its list (the Models controls are hidden)",
          s["wish"] and s["shows"]["wish"] and not s["shows"]["add"] and s["has"]["#wish-add"] and s["has"]["#wish-list"], s)
    page.click("#tour-back")
    s = at(page, "Models", "4 of 5")
    check("Back from the Wishlist step lands on the Models side: every Models step names its side", not s["wish"] and s["shows"]["add"] and not s["shows"]["wish"], s)
    page.click("#tour-skip-section")
    at(page, "Nexus", "")
    page.evaluate("() => tourStep(2)")   # (from the Nexus step, to a Models step)
    s = at(page, "Models", "3 of 5")
    check("arriving at a Models step from another section shows the Models side too", not s["wish"] and s["shows"]["add"], s)
    page.close()

    print("\n--- 2. The four Painting steps switch the real tab, and the tour puts everything back (Done) ---")
    page = new_page(b)
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.click("#tour-offer >> text=Skip")
    page.evaluate("() => { showTab('units'); setModelsView('wishes'); }")   # the Wishlist side open: to see it put back
    ids = page.evaluate("() => models.map(m => m.id)")
    page.evaluate("(id) => setCardOpen(id, true)", ids[-1])   # one unit card open: to see it put back
    page.evaluate("() => showTab('recipes')")
    page.click('#recipe-seg button[data-view="guides"]')
    page.evaluate("() => { const b = document.querySelector('#compendium-body button'); if (b) b.click(); }")   # something opened in Guides: to see it put back
    kept = page.evaluate("() => [settings.tab, settings.recipeView, wishMode, openCardId, [...openIds], JSON.stringify(guidesState), openCards.has('appearance-themes')]")
    check("the starting state has the Guides tab with something opened, the Wishlist side and a unit card open", kept[1] == "guides" and kept[2] is True and kept[3] == ids[-1]
          and json.loads(kept[5])["view"] != "home", kept)
    before = page.evaluate(SAVED)
    page.evaluate("() => startTour()")
    at(page, "Models", "1 of 5")
    next_(page, 5)
    at(page, "Nexus", "")
    next_(page)
    expect = [("recipes", "#recipe-home", "shows", "home"), ("colourlab", "#colourlab-view", "shows", "lab"), ("palette", "#palette-view", "shows", "palette"),
              ("guides", "#guides-view", "shows", "guides")]
    for i, (view, sel, _, key) in enumerate(expect):
        s = at(page, "Painting", f"{i + 1} of 4")
        fits = page.evaluate(FIT)
        check(f"Painting {i + 1} of 4 switches to {view} for real: the tab is selected, its content is on screen and ringed, "
              "and the tab row is ringed as well when both fit beside the card",
              s["view"] == view and s["selected"] == [view] and s["shows"][key] and s["has"][sel] and not s["overlap"]
              and s["has"]["#recipe-seg"] == fits, [s, fits])
        if i < 3: next_(page)
    words = page.evaluate("() => TOUR_STOPS.find(x => x.title === 'Painting').steps.map(x => x.line)")
    check("Painting has the Colour step between Recipes and Palette, with plain words", words[1] == "Find colours that work well together." and len(words) == 4, words)
    next_(page, 10)   # to Updates 2 of 2
    at(page, "Updates", "2 of 2")
    next_(page)
    gone(page)
    after = page.evaluate("() => [settings.tab, settings.recipeView, wishMode, openCardId, [...openIds], JSON.stringify(guidesState), openCards.has('appearance-themes')]")
    check("after Done the remembered section, Painting tab, Wishlist side, open unit card, Guides state and Settings fold are as they were", after == kept, [kept, after])
    check("and the Painting page itself shows Guides again, not the last tour tab",
          page.evaluate("() => !guidesView.classList.contains('hidden') && recipeHome.classList.contains('hidden') && paletteView.classList.contains('hidden')"))
    check("the tour changed nothing saved", page.evaluate(SAVED) == before)
    # the picture's rows are the real + Add sheet's rows
    real = page.evaluate("""() => { showTab('units'); setModelsView('models'); openAddSheet(); const rows = [...document.querySelectorAll('#add-sheet .as-row')];
        const out = { rows: rows.map(x => x.textContent), paths: rows.map(x => x.querySelector('path').getAttribute('d')), title: document.getElementById('as-title').textContent };
        closeAddSheet(true); return out; }""")
    check("the picture's title, row labels and icons match the real + Add sheet's (it was drawn from the same words)",
          real["rows"] == pic["rows"] and real["paths"] == pic["paths"] and real["title"] == pic["title"], [real, pic])
    page.close()

    print("\n--- 3. 360 x 640 light: Skip all and the phone's Back button put it all back too; unfinished Painting work is left alone ---")
    page = new_page(b, 360, 640, "light")
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.click("#tour-offer >> text=Skip")
    page.evaluate("() => { showTab('recipes'); }")
    page.click('#recipe-seg button[data-view="palette"]')
    kept = page.evaluate("() => [settings.tab, settings.recipeView, wishMode, openCardId, JSON.stringify(guidesState)]")
    before = page.evaluate(SAVED)
    page.evaluate("() => startTour()")
    at(page, "Models", "1 of 5")
    next_(page, 6)
    at(page, "Painting", "1 of 4")
    next_(page, 3)
    s = at(page, "Painting", "4 of 4")
    check("on the Guides step the tab is Guides and its content is ringed at 360 x 640", s["view"] == "guides" and s["shows"]["guides"] and s["has"]["#guides-view"], s)
    page.click("#tour-skip")
    gone(page)
    after = page.evaluate("() => [settings.tab, settings.recipeView, wishMode, openCardId, JSON.stringify(guidesState)]")
    check("Skip all from the Guides step puts back the Palette tab and the Guides state, and the Palette page shows again",
          after == kept and page.evaluate("() => !paletteView.classList.contains('hidden') && guidesView.classList.contains('hidden')") and page.evaluate(SAVED) == before, [kept, after])
    page.evaluate("() => startTour()")
    at(page, "Models", "1 of 5")
    next_(page, 3)   # the picture step
    page.go_back()
    gone(page)
    after = page.evaluate("() => [settings.tab, settings.recipeView, wishMode, openCardId, JSON.stringify(guidesState)]")
    check("the phone's Back button from a Models step ends the tour with everything as it was", after == kept and page.evaluate(SAVED) == before, [kept, after])
    # a recipe is open (work in hand): the Painting steps leave it, and ring the Painting piece of the bar
    page.evaluate("() => { openRecipe(book.recipes[0].id); }")
    page.wait_for_timeout(300)
    page.evaluate("() => startTour()")
    at(page, "Models", "1 of 5")
    next_(page, 6)
    s = at(page, "Painting", "1 of 4")
    check("with a recipe open, the Painting step leaves it open and rings the Painting piece of the bar instead of a tab row that is not there",
          page.evaluate("() => openRecipeId !== null") and s["has"][".tabs button[data-tab=\"recipes\"]"] and not s["overlap"], s)
    page.click("#tour-skip")
    gone(page)
    check("and the recipe is still open afterwards", page.evaluate("() => openRecipeId !== null && settings.recipeView !== 'guides'"))
    page.close()

    print("\n--- 4. No unit showing: the stage step is left out and the count reads 'of 4' ---")
    page = new_page(b, 390, 844, "dark", seed=NO_UNITS)
    page.goto(URL + "#help")
    page.wait_for_function("() => window.minifolioStarted === true")
    before = page.evaluate(SAVED)
    page.click("#tour-replay")
    lines = []
    for i in range(4):
        at(page, "Models", f"{i + 1} of 4")
        lines.append(page.inner_text("#tour-line"))
        if i < 3: next_(page)
    check("with no units the Models steps are Add, Import, Compare and Wishlist, counted '1 of 4' to '4 of 4', with no stage step",
          lines == ["Add your units here.", "Paste an army list or import a CSV file to add lots of units at once.",
                    "Paste a list to see what is ready, what needs painting and what is missing.", "Models you want go on your Wishlist."], lines)
    next_(page)
    at(page, "Nexus", "")
    page.click("#tour-back")
    s = at(page, "Models", "4 of 4")
    check("Back from Nexus lands on the Wishlist step, still '4 of 4'", s["wish"] and s["shows"]["wish"], s)
    page.click("#tour-skip")
    gone(page)
    check("nothing saved changed", page.evaluate(SAVED) == before)
    page.close()

    print("\n--- 5. A phone-width walk with motion on: the ring follows the new screens, card clear of it ---")
    page = new_page(b, 320, 568, "dark", "no-preference")
    page.goto(URL + "#help")
    page.wait_for_function("() => window.minifolioStarted === true")
    page.click("#tour-replay")
    bad = []
    for i, (t, c) in enumerate([("Models", f"{n} of 5") for n in range(1, 6)] + [("Nexus", "")] + [("Painting", f"{n} of 4") for n in range(1, 5)]):
        page.wait_for_function(IS_AT, arg=[t, c])
        page.wait_for_timeout(700)   # the screen and the ring finish moving
        s = page.evaluate(LOOK)
        if s["overlap"] or s["ring"][0] < 20 or s["ring"][1] < 20: bad.append((t, c, s))
        if i < 9: next_(page)
    check("Models 1 to 5, Nexus and Painting 1 to 4 at 320 x 568: ring on screen, card clear of it", not bad, bad)
    page.keyboard.press("Escape")
    gone(page)
    page.close()

    check("no page or console errors", not errors, errors)
    check("no browser pop-ups", not dialogs, dialogs)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
