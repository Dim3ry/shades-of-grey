# TR2a (v216): the "Show me around" tour in sections, with Back, Skip section and Skip all (structure only).
# Checks the new behaviour only: the section order and the screen each opens; Back from every step lands on the step before, its screen
# and its highlight (no scroll position left behind), across a section boundary too; Skip section from each section; Skip all, Done and
# the phone's Back button end it; the first step has no Back and the last has Back and Done; the "2 of 3" count in a section with more
# than one step (steps are added to the first section in the page for this, as TR2b will); the offer's new line; nothing saved changes;
# and the card's layout at 320 x 568, 360 x 640, 390 x 844 and 1280 wide, light and dark.
# The TR1 checks (offer once only, inert page, Tab kept in the card, replay button) stay in tests/test_v207_tr1.py.
# TR2b (v217) changed this file: the tour now has seven sections (Updates was added between Settings and Nexus) and real steps in them
# (Models 4, Painting 3, Mentor 2, Shopping 2, Settings 4, Updates 2, Nexus 1). So: SECTIONS lists each section's FIRST step; moving forward
# between sections uses Skip section (Next now walks every step, which tests/test_v217_tr2b.py checks); Back from a section's first step now lands on
# the LAST step of the section before (LAST, with its count and ring); the old section 3 no longer adds test steps to Models (it has four of its own);
# a step that scrolls its area into view (Settings, Updates) is not expected to be at scroll 0; and the layout check (section 4) walks each
# section's first step at every size (the same checks) instead of Next six times.
# TR4 (v223) changed this file: Models has five steps (a stage-button step is new) and Painting four (Colour is new), so the counts are "1 of 5" and
# "1 of 4", Models' first step rings + Add (was the switch and toolbar), Painting's first rings the Recipes list, and the last steps ring the
# Wishlist side's + Add model button and the Guides content. Section 3 now walks to "2 of 5" (the stage button) and back into "5 of 5". Every
# check is as it was.
# TR3 (v219) changed this file: Nexus now comes straight after Models (Models, Nexus, Painting, Mentor, Shopping, Settings, Updates), so Updates is
# the last section. SECTIONS, LAST and COUNT follow the new order; Nexus has no count, so the Back loop counts one step for it; the last section's
# first step is now Updates 1 of 2 (Back, Next, Skip all), so the "last step has Back and Done" check presses Next first, and Skip all is pressed
# on Updates 1 of 2 (it is hidden on the very last step); Skip section from Models 2 of 4 now lands on Nexus; the Shopping-to-Mentor Back check
# is at section 4, not 3.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed, errors, dialogs = [], [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

# section title, the screen it opens, the element its ring is round: the FIRST step of each section
SECTIONS = [("Models", "units", "#toggle-add"), ("Nexus", "dashboard", "#headline-card"), ("Painting", "recipes", "#recipe-home"),
            ("Mentor", "dashboard", "#mentor-button"), ("Shopping", "shopping", "#basket-button"), ("Settings", "settings", "#theme-card"),
            ("Updates", "updates", "#changelog")]
# the LAST step of each section but Updates: its count, screen and the element its ring is round (and whether it scrolls its area into view)
LAST = [("5 of 5", "units", "#wish-add", False), ("", "dashboard", "#headline-card", False),
        ("4 of 4", "recipes", "#guides-view", False), ("2 of 2", "dashboard", ".tour-pic", False),
        ("2 of 2", "shopping", "#shop-seg", False), ("4 of 4", "settings", "#more-seg", False)]
COUNT = ["1 of 5", "", "1 of 4", "1 of 2", "1 of 2", "1 of 4", "1 of 2"]   # the count on each section's first step

# The open tour as a person sees it: title, count, the buttons showing, the screen, scroll, whether the ring is round the step's own
# element (a point near the top middle of it is inside the ring), the card clear of the ring and inside the screen, targets 44 px or more.
STATE = """(sel) => {
    const t = document.getElementById('tour'), ring = t.querySelector('.tour-ring').getBoundingClientRect(), card = t.querySelector('.tour-card').getBoundingClientRect();
    const btns = [...t.querySelectorAll('.tour-card button')].filter(b => b.getClientRects().length && !b.closest('.hidden'));
    const shown = Object.keys(views).filter(k => !views[k].classList.contains('hidden'));
    const el = sel && document.querySelector(sel), r = el && el.getBoundingClientRect();
    const px = r && r.left + r.width / 2, py = r && r.top + Math.min(10, r.height / 2);
    const vw = document.documentElement.clientWidth;
    return { open: !t.classList.contains('hidden'), title: document.getElementById('tour-title').textContent,
             count: document.getElementById('tour-count').textContent, buttons: btns.map(b => b.textContent), shown: shown.join(),
             scrollY: Math.round(scrollY), ringRound: !!r && px >= ring.left && px <= ring.right && py >= ring.top && py <= ring.bottom,
             overlap: !(card.bottom <= ring.top || card.top >= ring.bottom || card.right <= ring.left || card.left >= ring.right),
             inside: card.left >= 0 && card.right <= vw && card.top >= 0 && card.bottom <= innerHeight,
             small: btns.filter(b => { const q = b.getBoundingClientRect(); return q.width < 44 || q.height < 44; }).map(b => b.textContent),
             sideways: document.documentElement.scrollWidth > vw, focusIn: t.contains(document.activeElement),
             launching: document.body.classList.contains('launching') };
}"""
SAVED = "() => JSON.stringify(Object.keys(localStorage).sort().map(k => [k, localStorage.getItem(k)]))"
RING_DONE = "() => typeof settings === 'object' && !document.body.classList.contains('ring-loading') && !document.querySelector('.mo-load')"
TITLE_IS = "([t, c]) => document.getElementById('tour-title').textContent === t && document.getElementById('tour-count').textContent === c"

def new_page(b, w=390, h=844, scheme="dark"):
    page = b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion="reduce", service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    return page

def at(page, n, count=None, sel=None):
    """Waits for section n's step (its first, unless count and sel say otherwise) to show and settle, then returns its state."""
    count = COUNT[n] if count is None else count
    page.wait_for_function(TITLE_IS, arg=[SECTIONS[n][0], count])
    page.wait_for_timeout(250)
    return page.evaluate(STATE, sel or SECTIONS[n][2])

def replay(page, loaded=False):
    """Starts the tour from the Show me around button on How it works (opened by its address, or from Settings once the app is open)."""
    if loaded:
        page.click('.tabs button[data-tab="settings"]')
        page.click('#more-seg button[data-page="help"]')
    else:
        page.goto(URL + "#help")
        page.wait_for_function("() => window.minifolioStarted === true")
    page.click("#tour-replay")

with sync_playwright() as p:
    b = p.chromium.launch()

    print("\n--- 1. 390 x 844 dark: the offer, the order going forward, then Back from every step ---")
    page = new_page(b)
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.wait_for_selector("#tour-offer")
    check("the offer says 'About two minutes.'", page.inner_text("#tour-offer-line") == "About two minutes.")
    before = page.evaluate(SAVED)
    page.click("#tour-offer >> text=Start")
    forward = []
    for n in range(7):
        s = at(page, n)
        forward.append((s["title"], s["shown"], s["ringRound"]))
        if n == 0: check("the first step has no Back", s["buttons"] == ["Next", "Skip section", "Skip all"], s)
        if n < 6: page.click("#tour-skip-section")
    check("sections in order Models, Nexus, Painting, Mentor, Shopping, Settings, Updates, each on its screen with its own ring",
          forward == [(t, v, True) for t, v, _ in SECTIONS], forward)
    check("the last section's first step has Back, Next and Skip all (no Skip section)", s["buttons"] == ["Back", "Next", "Skip all"], s)
    page.click("#tour-next")
    s = at(page, 6, "2 of 2", "#feedback-link")
    check("the very last step has Back and Done (no Skip section or Skip all)", s["buttons"] == ["Back", "Done"], s)
    page.click("#tour-back")
    at(page, 6)
    back = []
    for n in range(6, 0, -1):   # at the first step of section n: Back lands on the last step of the section before, then Back to its first
        page.evaluate("() => window.scrollTo(0, 400)")   # a scroll left over from the step before must not stay
        page.click("#tour-back") if n == 6 else page.keyboard.press("Enter")   # Back keeps the focus, so Enter presses it again
        count, shown, sel, scrolls = LAST[n - 1]
        s = at(page, n - 1, count, sel)
        back.append((s["title"], s["shown"], s["ringRound"], s["scrollY"] == 0 or scrolls, not s["overlap"], s["focusIn"]))
        if n == 4: check("Back across a section boundary (Shopping to Mentor) closes Shopping, opens Nexus and shows Mentor's picture, ringed",
                         s["shown"] == "dashboard" and s["ringRound"] and s["title"] == "Mentor", s)
        for _ in range((int(count.split()[2]) if count else 1) - 1):
            page.keyboard.press("Enter")
        s = at(page, n - 1)
    check("Back from the first step of each section lands on the last step of the one before: its screen and ring, card clear, focus in the card",
          back == [(SECTIONS[n - 1][0], LAST[n - 1][1], True, True, True, True) for n in range(6, 0, -1)], back)
    check("on the first step again there's no Back, and Next has the focus",
          "Back" not in s["buttons"] and page.evaluate("() => document.activeElement.id") == "tour-next", s)
    for n in range(6): page.click("#tour-skip-section")
    at(page, 6)
    page.click("#tour-next"); at(page, 6, "2 of 2", "#feedback-link")
    page.click("#tour-next")   # Done
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    s = page.evaluate(STATE, None)
    check("Done ends the tour on the start circle", s["launching"], s)
    check("Next, Back and Done changed nothing saved", page.evaluate(SAVED) == before)
    page.close()

    print("\n--- 2. 360 x 640 light: Skip section from each section; Skip all and the phone's Back button end it ---")
    page = new_page(b, 360, 640, "light")
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.click("#tour-offer >> text=Skip")
    replay(page, True)
    before = page.evaluate(SAVED)
    skipped = []
    for n in range(6):
        at(page, n)
        page.click("#tour-skip-section")
        s = at(page, n + 1)
        skipped.append((s["title"], s["shown"], s["ringRound"], s["focusIn"]))
    check("Skip section goes from each section to the first step of the next, with its screen and ring",
          skipped == [(t, v, True, True) for t, v, _ in SECTIONS[1:]], skipped)
    check("Skip section is hidden in the last section", "Skip section" not in s["buttons"], s)
    page.click("#tour-skip")   # Skip all, on Updates 1 of 2 (the very last step has none)
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    s = page.evaluate(STATE, None)
    gone = page.evaluate("() => views.updates.getBoundingClientRect().height === 0")
    check("Skip all ends the tour on the start circle, with nothing of Updates on screen", s["launching"] and gone, s)
    check("Skip section and Skip all changed nothing saved", page.evaluate(SAVED) == before)
    replay(page, True)
    before = page.evaluate(SAVED)
    at(page, 0)
    page.click("#tour-skip-section"); at(page, 1)
    page.go_back()
    page.wait_for_function("() => document.getElementById('tour').classList.contains('hidden')")
    check("the phone's Back button ends the tour on the start circle", page.evaluate(STATE, None)["launching"])
    check("the phone's Back button changed nothing saved", page.evaluate(SAVED) == before)
    page.close()

    print("\n--- 3. A section with more than one step: 'Models 2 of 5', Skip section from its middle, and Back into it from the next section ---")
    page = new_page(b, 390, 844, "light")
    page.goto(URL)
    page.wait_for_function(RING_DONE)
    page.click("#tour-offer >> text=Skip")
    replay(page, True)
    s = at(page, 0)
    check("the first step shows 'Models' with '1 of 5' beside it, and no Back", s["title"] == "Models" and s["count"] == "1 of 5" and "Back" not in s["buttons"], s)
    page.click("#tour-next")
    s = at(page, 0, "2 of 5", "li.unit .up-button")
    check("Next goes to 'Models 2 of 5' (the first unit card's stage button), with Back, Next, Skip section and Skip all", s["buttons"] == ["Back", "Next", "Skip section", "Skip all"] and s["ringRound"], s)
    page.click("#tour-skip-section")
    s = at(page, 1)
    check("Skip section from the middle of a section goes to the next section, Nexus, which has no count",
          s["title"] == "Nexus" and s["count"] == "" and s["shown"] == "dashboard", s)
    page.click("#tour-back")
    s = at(page, 0, "5 of 5", "#wish-add")
    check("Back from the next section lands on the last step of this one, 'Models 5 of 5', on Models",
          s["shown"] == "units" and s["ringRound"], s)
    page.close()

    print("\n--- 4. The card's layout at every size: buttons 44 px or more, card clear of the ring and on screen ---")
    for w, h, scheme in [(320, 568, "light"), (320, 568, "dark"), (360, 640, "dark"), (390, 844, "light"), (1280, 800, "dark")]:
        page = new_page(b, w, h, scheme)
        replay(page)
        bad = []
        for n in range(7):
            s = at(page, n)
            if s["overlap"] or not s["inside"] or s["small"] or s["sideways"] or not s["ringRound"]: bad.append((n, s))
            if n < 6: page.click("#tour-skip-section")
        check(f"{w} x {h} {scheme}: the first step of every section: the card fits, clear of the ring, all buttons 44 px or more, no sideways scroll", not bad, bad)
        page.close()

    check("no page errors", not errors, errors)
    check("no browser pop-ups", not dialogs, dialogs)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
