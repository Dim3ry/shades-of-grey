"""U4b (v89): a fresh load of the app shows the start page (the circle), with every section hidden.

Older tests were written when the app opened straight on the last section. Their load / seed helpers call leave_launch(page) once after
the page loads: it taps the segment for the section the app had saved (settings.tab, or the Dashboard), which puts the
page where those tests have always started. Tests of the start page itself skip it (see tests/test_v89_launch.py)."""

SETTINGS_PAGES = ("about", "guides", "settings", "help", "updates")   # X2: the pages of Tools and Settings

def is_launching(page):
    return page.evaluate("() => document.body.classList.contains('launching')")

# One page.evaluate does it all: it taps the same buttons a person would (a real click event on the segment or the cog), without
# Playwright's actionability waits, and the app switches section in the same call.
_TAP = """() => {
    if (typeof settings !== 'object') return null;                       // the app has not started yet
    if (!document.body.classList.contains('launching')) return false;    // nothing to do
    let tab = settings.tab || 'dashboard';
    const wantShopping = tab === 'shopping';                              // SHP2: Shopping is a screen of its own; the bar piece it lights is Painting
    if (wantShopping) tab = 'recipes';
    // X2: Settings, Help and Updates are pages of the fourth segment (Tools and Settings, data-tab guides); the header cog is gone
    const page = ['about', 'guides', 'compendium', 'settings', 'help', 'updates'].includes(tab);
    document.querySelector('.tabs button[data-tab="' + (page ? 'guides' : tab) + '"]').click();
    if (page && ['about', 'settings', 'help', 'updates'].includes(tab)) document.querySelector('#more-seg button[data-page="' + tab + '"]').click();
    if (wantShopping) openShopping();
    return true;
}"""

# v109 (Mo4b): leaving the circle is now a 1.5 s travel of four copies of the segments (class mo-tr, inside a .tabs layer) plus the Mentor button, so
# the same fast-forward covers the layer too; finishing its animations ends the travel and puts the real segments back.
# v93 (Mo3b): leaving the start page also runs a half-second move (the circle turns into the bar, the Mentor button glides down). Older tests
# only want to be on the section, so after the tap this helper jumps that move to its end (the same final state it reaches by itself) and waits
# for the real end condition: no picture of the old shape left and no animation left on the bar. Tests of the move itself (test_v93) do not use it.
_FINISH_BAR = """() => document.getAnimations().filter(a => a.effect && a.effect.target && a.effect.target.closest
    && a.effect.target.closest('.tabs, .mo-ring, .mo-ghost, .mo-tr')).forEach(a => a.finish())"""

def leave_launch(page):
    """Tap through the start page to the saved section. Does nothing when the start page is not showing."""
    if page.evaluate(_TAP) is None:
        page.wait_for_function("() => typeof settings === 'object'")
        page.evaluate(_TAP)
    page.evaluate(_FINISH_BAR)
    wait_settled(page)
    # (v130 waited here for MO6's full-screen loading screen to fade away. JF1 took that screen out at James's request: LR1's ring is back, and
    # leaving the start page removes it at once, so there is nothing left to wait for.)


OPEN_FB3_FOLDS = True


def open_settings(page):
    """X2: Settings is a page of the fourth segment (Tools and Settings) now that the header cog is gone: tap that segment, then Settings."""
    page.click('.tabs button[data-tab="guides"]')
    quiet(page)
    page.click('#more-seg button[data-page="settings"]')
    quiet(page)
    # FB3: Theme, Dark and Light, Stages, Mentor look, Colours (Appearance and Themes) and Counting visits and Shop links (Your data) are parts
    # inside two folded cards now. Older tests that use this helper work with those controls, not with the folding, so open both here.
    if not OPEN_FB3_FOLDS:
        return   # test_v54 is about the folding itself, so it switches this off and sees the cards shut, as a person does
    page.evaluate("""() => { for (const k of ['appearance-themes', 'your-data']) { const b = document.getElementById('card-fold-' + k + '-button');
        if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); } }""")


def tap_tab(page, name):
    """X2: tap the menu segment for a section name older tests use. Settings is a page of the fourth segment now (no cog), and the
    Compendium tab is gone: its name taps the fourth segment (Tools and Settings, which opens on Guides)."""
    if name == "settings":
        open_settings(page)
    else:
        page.click('nav button[data-tab="%s"]' % ("guides" if name == "compendium" else name))


# v92 (Mo3a): moving between screens takes 240 ms, and while it moves the old section is still drawn on top. Tests that look at a
# section right after a tap wait for the real end of the move (no layer left and no animation on any section), which is as soon
# as it has settled however slow the machine is, instead of a fixed delay.
_SETTLED = """() => !document.querySelector('.mo-out, .mo-box, .mo-ring, .mo-ghost, .mo-tr')
    && [...document.querySelectorAll('main > section, #recipe-home, #recipe-page')].every(e => e.getAnimations().length === 0)
    && document.querySelector('.tabs').getAnimations({ subtree: true }).length === 0"""

def wait_ring_done(page, timeout=10000):
    """v108 (Mo4a): a fresh load of the start page first plays the loading ring (about 1.2 s; the segments are hidden and untappable until it
    ends). Older tests of the start page mean the finished circle, so they wait for the ring to go. Does nothing with reduced motion (no ring)."""
    page.wait_for_function("() => typeof settings === 'object' && !document.querySelector('.mo-load') && !document.body.classList.contains('ring-loading')", timeout=timeout)


def wait_settled(page, timeout=15000):
    page.wait_for_function(_SETTLED, timeout=timeout)


# T1: waits for a real condition, used where older tests slept for a fixed time (300 to 500 ms after a load, 100 to 250 ms after a tap).
# app_ready: the page has finished loading and the app has started (it starts in one go when its scripts finish), plus two painted frames.
_READY = """() => document.readyState === 'complete' && typeof APP_VERSION === 'string' && typeof settings === 'object'
    && new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(true))))"""

def app_ready(page, timeout=15000):
    page.wait_for_function(_READY, timeout=timeout)

# quiet: two painted frames, then no short animation or transition is still running anywhere on the page. "Short" means ending within a second:
# the screen moves of this app take 240 to 500 ms, while a message's own display time (several seconds) must not be waited out, or the message
# would be gone before the test looks at it. An endless animation (a spinner) does not count either, and the wait stops after a second at most.
_QUIET = """() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))).then(() => new Promise(done => {
    const stop = performance.now() + 1000;
    const busy = () => document.getAnimations().some(a => { if (a.playState !== 'running' || !a.effect) return false;
        const t = a.effect.getComputedTiming(); return t.iterations !== Infinity && t.endTime <= 1000; });
    const check = () => busy() && performance.now() < stop ? requestAnimationFrame(check) : done();
    check(); }))"""

def quiet(page):
    page.evaluate(_QUIET)


def press_examples(page, which="clear"):
    """AB9: the examples strip (Clear examples, Keep them) is on Models only; before AB9 the same buttons were also on a card on the
    Dashboard and on Painting. Taps Models, presses the strip's button ("clear" or "keep"), then taps back to the section that was open
    (Painting comes back on the page it was on). Used by the older tests that pressed the buttons on the Dashboard or Painting card."""
    back = page.evaluate("() => settings.tab")
    tap_tab(page, "units")
    page.wait_for_timeout(80)
    page.click(f"#examples-card .{which}-examples")
    page.wait_for_timeout(150)
    if back and back != "units":
        tap_tab(page, back)
        page.wait_for_timeout(80)


def park_before_seeding(page):
    """IV2: a test that writes its own saved data into storage first opens the app, and a brand new app saves its starter book a moment after opening
    (more than once: the first draw, then a later redraw). A save that lands after the test's seed would overwrite it. So: wait for the app's first
    save, then move this page onto a plain page that runs none of the app (privacy.html), where the seed is safe. The caller then opens the app
    again with page.goto(URL) instead of reload."""
    page.wait_for_function("() => localStorage.getItem('shades-of-grey-recipes') !== null")
    page.goto(page.evaluate("() => location.origin") + "/privacy.html")
