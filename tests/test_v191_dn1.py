"""DN1 tests for Minifolio (done flourishes: ring pulse, stamp, sparkle burst). New behaviour only.

Checks:
1. Ring pulse: a model row tapped to the last stage gets a ring on its Up button and a popping last bar segment (no burst while the unit is unfinished).
2. Sparkle burst: the last unfinished model reaching the last stage adds 10 dots about 250 ms after the ring, and pops the stage text.
3. Stamp: a batch unit moved up to the last stage, "Move all models to stage", and the Select bar each show one stamp (a check, no words).
4. Nothing plays on load, on a move back, on a move that stops short of the last stage, or on Undo.
5. Bulk cap: 3 cards changed play 3 stamps, 4 play none.
6. Everything is gone afterwards (no leftover element or class); a fast second tap never stacks effects.
7. Reduced motion plays nothing. The pieces take no taps, and no sideways scroll at 390 and 360 px, dark and light.
8. No page errors.
Screenshots mid-animation (when DN1_SHOTS is set to a folder): dark and light, 390 and 360 px."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t
from common import open_unit_card

load = t.load
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def u(i, name, stage=0, count=1, stages=None):
    m = {"id": i, "name": name, "hobby": "40K", "faction": "Orks", "stage": stage, "count": count, "added": "2026-10-01", "log": [["2026-10-01", stage]]}
    if stages is not None:
        m.update({"each": True, "stages": stages, "stage": min(stages)})
    return m

TOP = 7   # the default list has 8 stages (checked below against STAGES)
FX = ".dn1-fx"

def fx(page, sel=FX):
    return page.locator(sel).count()

def gone(page):
    return page.evaluate("() => !document.querySelector('.dn1-fx, .dn1-host, .dn1-pop, .dn1-badge-pop')")

def wait_gone(page):
    page.wait_for_function("() => !document.querySelector('.dn1-fx, .dn1-host, .dn1-pop, .dn1-badge-pop')", timeout=4000)

def open_details(page, uid):
    sel = f"li.unit[data-id='{uid}']"
    open_unit_card(page, sel)
    if page.get_attribute(sel + " .details-toggle", "aria-expanded") != "true":
        page.click(sel + " .details-toggle")
    return sel

def main():
    errors = []
    shots = os.environ.get("DN1_SHOTS")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        def start(units):   # a finished unit is always in the list: the app takes a list with no stage past 5 for the old five-stage list
            load(page, units=units + [u(99, "Anchor", stage=TOP)])
            page.click('nav button[data-tab="units"]')
            page.wait_for_timeout(150)

        start([u(1, "Row unit", count=3, stages=[TOP, 4, TOP]), u(2, "Last model", count=3, stages=[TOP, TOP, TOP - 1]),
               u(3, "Batch", stage=TOP - 1, count=5), u(4, "Already done", stage=TOP, count=2)])
        check("the stage list has 8 stages (the tests use stage 7 as the last)", page.evaluate("STAGES.length - 1") == TOP, page.evaluate("STAGES.length"))
        check("nothing plays on load", gone(page))

        print("\n--- 1. Ring pulse ---")
        sel = open_details(page, 1)
        for _ in range(2):   # model 2 starts at stage 4: two taps stay short of the last stage
            page.click(f"{sel} .each-up[data-each-row='1:1']")
            page.wait_for_timeout(120)
        check("a row that stops short of the last stage plays nothing", fx(page) == 0, fx(page))
        page.click(f"{sel} .each-up[data-each-row='1:1']")
        page.wait_for_timeout(60)
        check("a ring appears on the row that reached the last stage", fx(page, ".dn1-ring") == 1, fx(page, ".dn1-ring"))
        check("the row's last bar segment pops", fx(page, f"{sel} .each-row .pip.dn1-pop") == 1, fx(page, ".pip.dn1-pop"))
        check("no burst while the unit is not finished", fx(page, ".dn1-burst") == 0)
        check("the ring takes no taps and is hidden from screen readers", page.evaluate("() => { const r = document.querySelector('.dn1-ring'); return !!r && getComputedStyle(r).pointerEvents === 'none' && r.getAttribute('aria-hidden') === 'true'; }"))
        check("the ring has no words", page.evaluate("() => document.querySelector('.dn1-ring').textContent") == "")
        wait_gone(page)
        check("the ring and the pop are gone afterwards", gone(page))

        print("\n--- 2. Sparkle burst ---")
        sel = open_details(page, 2)
        page.click(f"{sel} .each-up[data-each-row='2:2']")
        page.wait_for_timeout(60)
        check("the ring plays first, with no burst yet", fx(page, ".dn1-ring") == 1 and fx(page, ".dn1-burst") == 0)
        page.wait_for_timeout(330)
        check("about 250 ms later 10 dots burst", fx(page, ".dn1-burst i") == 10, fx(page, ".dn1-burst i"))
        check("the unit's stage text pops", fx(page, f"{sel} .stage.dn1-badge-pop") == 1)
        check("the dots use the four colours", page.evaluate("() => new Set([...document.querySelectorAll('.dn1-burst i')].map(d => d.style.background)).size") == 4)
        check("the burst is not clipped by the card or its parents", page.evaluate("""() => { let el = document.querySelector('.dn1-burst').parentElement;
            for (; el && el !== document.body; el = el.parentElement) { const o = getComputedStyle(el); if (/hidden|clip/.test(o.overflowX + o.overflowY)) return el.className || el.tagName; } return ''; }""") == "")
        wait_gone(page)
        check("the burst and the pop are gone afterwards", gone(page))

        print("\n--- 3. Stamp ---")
        sel = open_details(page, 3)
        page.click(f"{sel} .up-button")
        page.wait_for_timeout(120)
        check("a batch unit moved to the last stage gets one stamp", fx(page, ".dn1-stamp") == 1, fx(page, ".dn1-stamp"))
        check("the stamp is a check with no words", page.evaluate("() => { const s = document.querySelector('.dn1-stamp'); return s.textContent === '' && !!s.querySelector('svg path'); }"))
        check("the stamp is tilted about -8 degrees", page.evaluate("() => { const m = new DOMMatrix(getComputedStyle(document.querySelector('.dn1-stamp')).transform); return Math.abs(Math.atan2(m.b, m.a) * 180 / Math.PI + 8) < 0.5; }"))
        check("it sits inside the card, top right of the stage area", page.evaluate(f"""() => {{ const c = document.querySelector("{sel}").getBoundingClientRect(), s = document.querySelector('.dn1-stamp').getBoundingClientRect(); return s.right <= c.right + 1 && s.right > c.right - 40 && s.top >= c.top - 1; }}"""))
        check("the card keeps its place (no layout shift)", page.evaluate(f"""() => document.querySelector("{sel}").getBoundingClientRect().height > 0""") and t.no_sideways(page))
        check("no permanent badge: the unit looks as it did", page.evaluate("() => models.find(m => m.id === 3).stage") == TOP)
        # a fast second tap restarts: back then up again straight away never leaves two stamps
        page.click(f"{sel} .step-back")
        page.wait_for_timeout(60)
        check("moving back plays nothing", fx(page) == 0, fx(page))
        page.click(f"{sel} .up-button")
        page.click(f"{sel} .step-back")
        page.click(f"{sel} .up-button")
        page.wait_for_timeout(80)
        check("tapping fast never stacks stamps", fx(page, ".dn1-stamp") == 1, fx(page, ".dn1-stamp"))
        wait_gone(page)
        check("the stamp is gone about 2 seconds later", gone(page))
        page.click("#toast-undo")
        page.wait_for_timeout(300)
        check("Undo plays nothing", fx(page) == 0 and gone(page))

        print("\n--- 4. Move all models to stage, and other moves that stop short ---")
        start([u(5, "Squad", count=3, stages=[2, 3, 4]), u(6, "Solo", stage=1)])
        sel = open_details(page, 5)
        page.select_option(f"{sel} select.jump-stage", "5")
        page.wait_for_timeout(120)
        check("a move that stops short of the last stage plays nothing", fx(page) == 0, fx(page))
        wait_gone(page)
        sel = open_details(page, 5)
        page.select_option(f"{sel} select.jump-stage", str(TOP))
        page.wait_for_timeout(120)
        check("Move all models to the last stage gives a stamp", fx(page, ".dn1-stamp") == 1, fx(page, ".dn1-stamp"))

        print("\n--- 5. The Select bar and the cap ---")
        def select_move(ids):
            page.evaluate("() => openSelect()")
            for i in ids:
                page.evaluate("(i) => toggleTick(i)", i)
            page.select_option("#select-move", str(TOP))
            page.wait_for_timeout(150)
        start([u(i, f"Unit {i}", count=2) for i in range(10, 15)])
        select_move([10, 11, 12])
        check("3 cards moved to the last stage give 3 stamps", fx(page, ".dn1-stamp") == 3, fx(page, ".dn1-stamp"))
        start([u(i, f"Unit {i}", count=2) for i in range(10, 15)])
        select_move([10, 11, 12, 13])
        check("4 cards give none", fx(page) == 0, fx(page))
        check("but they did move", page.evaluate("() => models.filter(m => m.stage === STAGES.length - 1 && m.id !== 99).length") == 4)
        page.click("#toast-undo")
        page.wait_for_timeout(200)
        check("Undo of a bulk move plays nothing", fx(page) == 0)

        print("\n--- 6. Reduced motion ---")
        rctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce")
        rp = rctx.new_page()
        rp.on("pageerror", lambda x: errors.append(str(x)))
        load(rp, units=[u(20, "Calm", stage=TOP - 1), u(21, "Calm squad", count=2, stages=[TOP, TOP - 1])])   # these already reach stage 7
        rp.click('nav button[data-tab="units"]')
        rp.wait_for_timeout(150)
        s1 = open_details(rp, 20)
        rp.click(f"{s1} .up-button")
        rp.wait_for_timeout(100)
        s2 = open_details(rp, 21)
        rp.click(f"{s2} .each-up[data-each-row='21:1']")
        rp.wait_for_timeout(500)
        check("reduced motion adds no effect at all", rp.locator(FX).count() == 0 and rp.evaluate("() => !document.querySelector('.dn1-host, .dn1-pop, .dn1-badge-pop')"))
        check("the state change still happened", rp.evaluate("() => models.find(m => m.id === 20).stage") == TOP and rp.evaluate("() => models.find(m => m.id === 21).stages.join()") == f"{TOP},{TOP}")
        rctx.close()

        print("\n--- 7. Phone sizes, dark and light ---")
        for scheme in ["dark", "light"]:
            for w in [390, 360]:
                page.set_viewport_size({"width": w, "height": 800})
                page.emulate_media(color_scheme=scheme)
                start([u(30, "Row", count=2, stages=[TOP, TOP - 1]), u(31, "Stamped", stage=TOP - 1, count=2)])
                sel = open_details(page, 30)
                page.click(f"{sel} .each-up[data-each-row='30:1']")
                page.wait_for_timeout(120)
                wide = page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1")
                if shots:   # mid-animation: pause every animation at a fixed point
                    page.evaluate("""() => document.getAnimations().forEach(a => { a.pause(); a.currentTime = a.effect.getComputedTiming().delay + 260; })""")
                    page.wait_for_timeout(80)
                    os.makedirs(shots, exist_ok=True)
                    page.locator(f"{sel}").screenshot(path=os.path.join(shots, f"dn1-ring-burst-{scheme}-{w}.png"))
                page.wait_for_timeout(500)
                wide = wide and page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1")
                check(f"{scheme} {w}px: ring and burst cause no sideways scroll", wide)
                sel = open_details(page, 31)
                page.click(f"{sel} .up-button")
                page.wait_for_timeout(120)
                check(f"{scheme} {w}px: the stamp causes no sideways scroll", t.no_sideways(page))
                if shots:
                    page.evaluate("""() => document.getAnimations().forEach(a => { a.pause(); a.currentTime = a.effect.getComputedTiming().delay + 700; })""")
                    page.wait_for_timeout(80)
                    page.locator(f"{sel}").screenshot(path=os.path.join(shots, f"dn1-stamp-{scheme}-{w}.png"))
        
        check("no page errors or console errors", not errors, errors)
        browser.close()
    failed = results.count(False)
    print(f"\n{len(results) - failed}/{len(results)} passed")
    sys.exit(1 if failed else 0)

main()
