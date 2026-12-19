# TR2b (v217): the longer "Show me around" tour: 18 steps in seven sections, and a drawn picture of Mentor.
# Checks the new behaviour only: the 18 steps in order with their counters and exact words; every step's area exists, is on screen, has the ring
# round it and the card clear of it, at four sizes, light and dark, in every theme; the Mentor picture (the example question, a real Guides line,
# not tappable, opens no Mentor, follows the chosen Mentor look); Back and Skip section across the new sections; the Updates steps when Updates
# is the page the app remembers; the Models and Appearance choices put back; nothing saved changes; the Feedback line is true to Help; no errors.
# TR3 (v219) changed this file: Nexus now comes straight after Models (Models 4, Nexus 1, Painting 3, Mentor 2, Shopping 2, Settings 4, Updates 2), so
# Updates is last. STEPS follows the new order and every step number below shifts to match (Ask Mentor 8, the picture 9, the scrolling steps 12 to 14, 16
# and 17); the Updates steps now end the tour, so the Back/Skip section walk ends on Updates 2 of 2 instead of Nexus. The order itself is checked in
# tests/test_v219_tr3.py.
# TR4 (v222) changed this file: Models has a new second step ("Move a unit up a stage as you paint.", the first unit card's stage button; left out when no
# unit is showing, which the examples-cleared run below covers with NO_UNITS_STEPS) and its first step is now only + Add ("Add your units here."); the
# Import and Compare steps ring the drawn copy of the + Add sheet (the picture shows on three steps now: Models 3 and 4 and Mentor 2); the Wishlist step
# rings the Wishlist side's + Add model button and list; Painting has four steps (Colour is new) and each rings the tab's own content. So there are
# 20 steps (19 with no unit showing), STEPS has the new words and the element each ring is round, and every step number from the Nexus step on shifts
# by two (Ask Mentor 10, the picture 11, the scrolling steps 14 to 16, 18 and 19). The exact words and rings of the new Models and Painting steps are
# in tests/test_v222_tr4.py too; nothing here was loosened.
# The structure checks (offer once, inert page, Done, Skip all, the phone's Back button) stay in test_v207_tr1.py and test_v216_tr2a.py.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed, errors, dialogs = [], [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

# (section, count, words, the screen, the element the ring must be round)
STEPS = [
    ("Models", "1 of 5", "Add your units here.", "units", "#toggle-add"),
    ("Models", "2 of 5", "Move a unit up a stage as you paint.", "units", "li.unit .up-button"),
    ("Models", "3 of 5", "Paste an army list or import a CSV file to add lots of units at once.", "units", ".tour-pic"),
    ("Models", "4 of 5", "Paste a list to see what is ready, what needs painting and what is missing.", "units", '.tour-pic [data-row="paste"]'),
    ("Models", "5 of 5", "Models you want go on your Wishlist.", "units", "#wish-add"),
    ("Nexus", "", "Your home. A summary of all your progress.", "dashboard", "#headline-card"),
    ("Painting", "1 of 4", "Recipes and colour schemes for your models.", "recipes", "#recipe-home"),
    ("Painting", "2 of 4", "Find colours that work well together.", "recipes", "#colourlab-view"),
    ("Painting", "3 of 4", "Keep track of the paints you own.", "recipes", "#palette-view"),
    ("Painting", "4 of 4", "A built-in knowledge base of how-to guides and advice.", "recipes", "#guides-view"),
    ("Mentor", "1 of 2", "Ask a painting question from any screen.", "dashboard", "#mentor-button"),
    ("Mentor", "2 of 2", "Mentor answers basic painting questions from the Guides, and can help you find your way around the app.", "dashboard", ".tour-pic"),
    ("Shopping", "1 of 2", "Turn your wish list into real purchases.", "shopping", "#basket-button"),
    ("Shopping", "2 of 2", "Paints, gear and models are all here.", "shopping", "#shop-seg"),
    ("Settings", "1 of 4", "Pick a theme, light or dark.", "settings", "#theme-card"),
    ("Settings", "2 of 4", "Rename your stages or add your own.", "settings", "#stages-card"),
    ("Settings", "3 of 4", "Change how Mentor looks.", "settings", "#mentor-look-card"),
    ("Settings", "4 of 4", "Backups, help and more. Have a look around yourself.", "settings", "#more-seg"),
    ("Updates", "1 of 2", "The latest 5 changes are listed here.", "updates", "#changelog"),
    ("Updates", "2 of 2", "Tell us what you think. No account needed. Only what you type and the app version are sent.", "updates", "#feedback-link"),
]
LAST = len(STEPS) - 1
# With no unit showing (examples cleared) the stage step is left out and Models counts "of 4".
NO_UNITS_STEPS = []
for _sec, _cnt, *_rest in [x for i, x in enumerate(STEPS) if i != 1]:
    if _sec == "Models": _cnt = "%d of 4" % (len(NO_UNITS_STEPS) + 1)
    NO_UNITS_STEPS.append((_sec, _cnt, *_rest))

# One step as a person sees it: its words, the screen, whether its area exists and has its top edge on screen, whether the ring is round it
# (a point near the top middle of the area is inside the ring), the card clear of the ring and on screen, buttons 44 px or more, no sideways scroll.
STATE = """(sel) => {
    const t = document.getElementById('tour'), ring = t.querySelector('.tour-ring').getBoundingClientRect(), card = t.querySelector('.tour-card').getBoundingClientRect();
    const btns = [...t.querySelectorAll('.tour-card button')].filter(b => b.getClientRects().length && !b.closest('.hidden'));
    const el = sel && document.querySelector(sel), r = el && el.getBoundingClientRect();
    const vw = document.documentElement.clientWidth, px = r && r.left + r.width / 2, py = r && r.top + Math.min(10, r.height / 2);
    return { title: document.getElementById('tour-title').textContent, count: document.getElementById('tour-count').textContent,
             line: document.getElementById('tour-line').textContent, shown: Object.keys(views).filter(k => !views[k].classList.contains('hidden')).join(),
             exists: !!el, onScreen: !!r && px >= 0 && px <= vw && py >= 0 && py <= innerHeight,
             ringRound: !!r && px >= ring.left && px <= ring.right && py >= ring.top && py <= ring.bottom,
             overlap: !(card.bottom <= ring.top || card.top >= ring.bottom || card.right <= ring.left || card.left >= ring.right),
             inside: card.left >= 0 && card.right <= vw && card.top >= 0 && card.bottom <= innerHeight,
             small: btns.filter(b => { const q = b.getBoundingClientRect(); return q.width < 44 || q.height < 44; }).map(b => b.textContent),
             sideways: document.documentElement.scrollWidth > vw, scrollY: Math.round(scrollY), picShown: !document.querySelector('.tour-pic').classList.contains('hidden') };
}"""
SAVED = "() => JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))"
RING_DONE = "() => typeof settings === 'object' && !document.body.classList.contains('ring-loading') && !document.querySelector('.mo-load')"
IS_AT = "([t, c]) => document.getElementById('tour-title').textContent === t && document.getElementById('tour-count').textContent === c"

def new_page(b, w=390, h=844, scheme="dark", seed=None):
    page = b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion="reduce", service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    if seed: page.add_init_script(seed)
    return page

def at(page, i, steps=None):
    """Waits for step i to show, lets the ring settle, and returns its state."""
    section, count, _, _, sel = (steps or STEPS)[i]
    page.wait_for_function(IS_AT, arg=[section, count])
    page.wait_for_timeout(90)
    return page.evaluate(STATE, sel)

def replay(page):
    page.goto(URL + "#help")
    page.wait_for_function("() => window.minifolioStarted === true")
    page.click("#tour-replay")

def walk(page, steps=None):
    """Goes through every step with Next; returns what each one looked like."""
    steps = steps or STEPS
    out = []
    for i in range(len(steps)):
        out.append(at(page, i, steps))
        if i < len(steps) - 1: page.click("#tour-next")
    return out

def bad_steps(states, steps=None):
    """The steps whose area, ring or card is not right (the screen is checked too)."""
    steps = steps or STEPS
    bad = []
    for i, s in enumerate(states):
        if not (s["exists"] and s["onScreen"] and s["ringRound"] and not s["overlap"] and s["inside"] and not s["small"] and not s["sideways"]
                and s["shown"] == steps[i][3]): bad.append((i + 1, s))
    return bad

# An existing user with some units, the Updates page as the section the app remembers (so a start from the circle leads to it).
UPDATES_SEED = """(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear();
    localStorage.setItem('mini-tracker-models', JSON.stringify([{ id: 1, name: 'Captain', hobby: '40K', faction: 'Ultramarines', stage: 2, count: 1 }]));
    localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'updates', examplesChecked: true, recipeExamplesChecked: true, tourAsked: true }));
    sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();"""
# Nothing added (no examples), stages renamed, shop links off.
BARE_SEED = """(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear();
    localStorage.setItem('mini-tracker-models', '[]');
    localStorage.setItem('shades-of-grey-recipes', JSON.stringify({ recipes: [], paints: [], schemes: [] }));
    localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'help', examplesChecked: true, recipeExamplesChecked: true, hideShops: true,
        stages: ['Bare', 'Built', 'Painting', 'Finished'], doneFrom: 3 }));
    sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();"""

with sync_playwright() as p:
    b = p.chromium.launch()

    print("\n--- 1. 390 x 844 dark: the offer, then the 20 steps in order, with their counters and exact words ---")
    page = new_page(b)
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.wait_for_selector("#tour-offer")
    check("the offer line is still 'About two minutes.'", page.inner_text("#tour-offer-line") == "About two minutes.")
    before = page.evaluate(SAVED)
    page.click("#tour-offer >> text=Start")
    states = walk(page)
    check("20 steps, in the order Models 5, Nexus 1, Painting 4, Mentor 2, Shopping 2, Settings 4, Updates 2, with 'N of M' counters (none in Nexus)",
          [(s["title"], s["count"]) for s in states] == [(a, c) for a, c, *_ in STEPS], [(s["title"], s["count"]) for s in states])
    check("every step's words match the list exactly", [s["line"] for s in states] == [w for _, _, w, *_ in STEPS], [s["line"] for s in states])
    check("every step's area exists and is on screen, with the ring round it, the card clear of it and inside the screen, and its screen open",
          not bad_steps(states), bad_steps(states))
    check("the Ask Mentor step stays on Nexus and opens no Mentor", states[10]["shown"] == "dashboard" and not page.evaluate("() => !!mentorState || !!document.querySelector('.mentor-backdrop')"))
    check("a picture shows on the two Models picture steps and the Mentor picture step, and on no other",
          [i for i, s in enumerate(states) if s["picShown"]] == [2, 3, 11], [i for i, s in enumerate(states) if s["picShown"]])
    check("the Settings and Updates steps scroll their area into view (the page is scrolled), the others stay at the top",
          all((s["scrollY"] > 0) == (i in (1, 14, 15, 16, 18, 19)) for i, s in enumerate(states)), [s["scrollY"] for s in states])
    page.click("#tour-next")   # Done
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    check("the whole tour changed nothing saved, and the section the app remembers is unchanged",
          page.evaluate(SAVED) == before and page.evaluate("() => settings.tab") == "dashboard")
    help_text = page.evaluate("() => document.getElementById('view-help').textContent.replace(/\\s+/g, ' ')")
    check("the Feedback line stays true to Help: Help says there's no account and that what you type plus the version number go to the form; the line never says 'anonymous'",
          "no account" in help_text and "what you type there plus the app's version number" in help_text and "anonymous" not in STEPS[19][2].lower(), help_text[:80])
    check("the Help text for Show me around names the seven sections and Skip section",
          all(w in help_text for w in ["Models, Nexus, Painting, Mentor, Shopping, Settings and Updates", "Skip section"]))
    check("'The latest 5 changes' matches the page: UPDATES_SHOWN is 5 and the list shows 5",
          page.evaluate("() => UPDATES_SHOWN === 5 && document.querySelectorAll('#changelog .release').length === 5"))
    page.close()

    print("\n--- 2. The Mentor picture: the example question, a real Guides line, not tappable, no real Mentor, the chosen look ---")
    page = new_page(b, 390, 844, "dark")
    replay(page)
    before = page.evaluate(SAVED)
    for _ in range(11): page.click("#tour-next")
    at(page, 11)
    pic = page.evaluate("""() => { const el = document.querySelector('.tour-pic'), r = el.getBoundingClientRect();
        const real = GUIDE_ENTRIES.find(e => (e.keywords || []).includes('streaky paint'));
        const asked = el.querySelector('.mentor-me p'), line = el.querySelector('.mentor-lead');
        const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return { asked: asked && asked.textContent, line: line && line.textContent, realSummary: real && real.summary, inGuides: !!line && GUIDE_ENTRIES.some(e => e.summary === line.textContent),
                 inert: el.inert, hidden: el.getAttribute('aria-hidden'), noPress: el.querySelectorAll('button, a, input, textarea, select, [tabindex], [role=button]').length === 0,
                 pointer: getComputedStyle(el).pointerEvents, hitIsTour: !!hit && hit.closest('#tour') !== null && !el.contains(hit),
                 orbClasses: (el.querySelector('.mentor-orbbox svg') || { classList: [] }).classList.value, live: !!el.querySelector('.ml-live') }; }""")
    check("it shows the example question 'How do I stop my paint going streaky?'", pic["asked"] == "How do I stop my paint going streaky?", pic)
    check("under it is the first line of the real Guides answer: the summary of the Guides entry listing 'streaky paint', not text of its own",
          bool(pic["line"]) and pic["line"] == pic["realSummary"] and pic["inGuides"], pic)
    check("it is only a picture: inert, hidden from screen readers, no button, link or box in it, and a tap on it reaches the tour's own layer",
          pic["inert"] and pic["hidden"] == "true" and pic["noPress"] and pic["pointer"] == "none" and pic["hitIsTour"], pic)
    r = page.evaluate("() => { const r = document.querySelector('.tour-pic').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
    page.mouse.click(r[0], r[1])
    page.keyboard.type("hello")
    page.wait_for_timeout(150)
    check("tapping and typing on it opens no Mentor, makes no question and changes nothing saved; the tour is still on that step",
          not page.evaluate("() => !!mentorState || !!document.querySelector('.mentor-backdrop') || mentorMessages.length > 0")
          and page.evaluate(SAVED) == before and page.evaluate("() => document.getElementById('tour-count').textContent") == "2 of 2")
    check("the picture's orb holds still (no look motion)", not pic["live"], pic)
    looks = {}
    for look in ("futuristic", "magical", "grounded"):
        page.evaluate("(l) => { settings.mentorLook = l; tourStep(11); }", look)
        page.wait_for_timeout(100)
        looks[look] = page.evaluate("() => document.querySelector('.tour-pic .mentor-orbbox svg').classList.value")
    check("it uses the person's chosen Mentor look: the orb in the picture is Futuristic, Magical or Grounded to match the setting",
          all(f"ml-{l}" in c for l, c in looks.items()) and all(sum(f"ml-{o}" in c for o in looks) == 1 for c in looks.values()), looks)
    check("it uses the same classes as the real window (window, orb box, question, answer, box, send)",
          page.evaluate("""() => ['.mentor-window', '.mentor-orbbox', '.mentor-me', '.mentor-reply .mentor-lead', '.mentor-input', '.mentor-send'].every(q => document.querySelector('.tour-pic ' + q))"""))
    page.close()

    print("\n--- 3. Back and Skip section across the new sections ---")
    page = new_page(b, 360, 640, "light")
    replay(page)
    before = page.evaluate(SAVED)
    for _ in range(11): page.click("#tour-next")
    at(page, 11)
    page.click("#tour-back")
    s = at(page, 10)
    check("Back from Mentor 2 of 2 goes to Mentor 1 of 2 and the picture goes away, the round button ringed", s["shown"] == "dashboard" and not s["picShown"] and s["ringRound"], s)
    page.click("#tour-skip-section")
    s = at(page, 12)
    check("Skip section from Mentor goes to Shopping 1 of 2 and opens Shopping", s["shown"] == "shopping" and s["ringRound"], s)
    page.click("#tour-skip-section")
    s = at(page, 14)
    check("Skip section from Shopping goes to Settings 1 of 4 with its Appearance and Themes part open and scrolled to", s["shown"] == "settings" and s["ringRound"] and s["scrollY"] > 0, s)
    page.click("#tour-next"); page.click("#tour-next")
    page.click("#tour-skip-section")
    s = at(page, 18)
    check("Skip section from the middle of Settings goes to Updates 1 of 2 on the Updates page", s["shown"] == "updates" and s["ringRound"], s)
    page.click("#tour-back")
    s = at(page, 17)
    check("Back from Updates 1 of 2 goes to Settings 4 of 4 (the tab row, at the top of Settings)", s["shown"] == "settings" and s["ringRound"] and s["scrollY"] == 0, s)
    page.click("#tour-skip-section"); at(page, 18)
    page.click("#tour-next")
    s = at(page, 19)
    check("Updates 2 of 2 (the Give feedback button) is the very last step: Back and Done only", s["shown"] == "updates" and s["ringRound"], s)
    page.click("#tour-back")
    s = at(page, 18)
    check("Back once more goes to Updates 1 of 2 (the list of changes), not to the top of the page", s["ringRound"] and s["shown"] == "updates", s)
    page.click("#tour-skip")
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    check("Back and Skip section changed nothing saved", page.evaluate(SAVED) == before)
    page.close()

    print("\n--- 4. Updates is the page the app remembers: the Updates steps work, and the app still remembers it afterwards ---")
    page = new_page(b, 390, 844, "dark", UPDATES_SEED)
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.wait_for_timeout(300)
    page.evaluate("() => { setModelsView('wishes'); }")   # the Wishlist side open, to see it put back
    before = page.evaluate(SAVED)
    kept = page.evaluate("() => [settings.tab, wishMode, openCards.has('appearance-themes')]")
    page.evaluate("() => startTour()")
    states = walk(page)
    check("with Updates remembered, all 20 steps still show their area, ring and card right", not bad_steps(states), bad_steps(states))
    page.click("#tour-next")
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    after = page.evaluate("() => [settings.tab, wishMode, openCards.has('appearance-themes')]")
    check("afterwards the app still remembers Updates, the Wishlist side is back, Appearance and Themes is shut again, and nothing saved changed",
          kept == ["updates", True, False] and after == kept and page.evaluate(SAVED) == before, [kept, after])
    page.close()

    print("\n--- 5. Every size, light and dark, every theme; and with cleared examples, renamed stages and shop links off ---")
    runs = [(320, 568, "light", "classic", BARE_SEED), (320, 568, "dark", "parchment", None), (360, 640, "dark", "forge", None),
            (390, 844, "light", "bench", None), (1280, 800, "dark", "classic", None)]
    for w, h, scheme, theme, seed in runs:
        page = new_page(b, w, h, scheme, seed)
        page.goto(URL + "#help")
        page.wait_for_function("() => window.minifolioStarted === true")
        page.evaluate("(t) => { settings.theme = t; setAppearanceMark(); }", theme)
        page.click("#tour-replay")
        before = page.evaluate(SAVED)
        steps = NO_UNITS_STEPS if seed else STEPS   # (the seeded run has no units, so no stage step)
        states = walk(page, steps)
        page.click("#tour-next")
        label = f"{w} x {h} {scheme}, {theme} theme" + (", no examples, renamed stages, shop links off" if seed else "")
        check(f"{label}: all {len(steps)} steps: area on screen, ring round it, card clear and inside, buttons 44 px or more, no sideways scroll", not bad_steps(states, steps), bad_steps(states, steps))
        check(f"{label}: nothing saved changed", page.evaluate(SAVED) == before)
        page.close()

    check("no page or console errors", not errors, errors)
    check("no browser pop-ups", not dialogs, dialogs)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
