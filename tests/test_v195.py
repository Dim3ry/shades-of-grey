"""MH1 tests for Minifolio: Mentor answers "how do I" and glow questions with a technique entry, not colour pairings (new behaviour only).
1. The engine: the glow questions from George's bug report lead with a technique guide or detail recipe, and an orange glow leads with a glow recipe.
2. Colour pairings still lead when a pairing is asked ("what goes with orange", "what colours go with orange armour").
3. The window at 360x640 dark: the glow answer shows a link to the entry, with no sideways scroll (GC1 later added shade cards: see test_v197.py).
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v24 as t

results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

# the answer, with what the first source is (a guide's category, or "detail" for a recipe)
ASK = """(qs) => qs.map((q) => { const a = MinifolioMentor.mentorAnswer(q, { index: knowledgeIndex(), paints: [], tips: MENTOR_TIPS });
    const s = a.sources && a.sources[0], e = s && s.type !== 'colour-lab' ? knowledgeIndex().get(s.key) : null;
    return { q, kind: a.kind, band: a.band || '', lead: a.lead, key: s ? s.key : '', type: s ? s.type : '', picks: (a.picks || []).length,
             tech: !!e && (e.kind === 'detail' || e.category === 'techniques') }; })"""

GLOW = ["How can I make orange glow", "Orange glow", "how do I paint a glow", "how to do OSL", "how can I make red glow", "green glow effect", "glowing eyes"]
PAIRING = ["what goes with orange", "what colours go with orange armour", "what colour for orange glowing eyes", "what matches orange eyes"]

def open_it(page):
    page.click("#mentor-button")
    page.wait_for_selector(".mentor-window")
    page.wait_for_function("() => document.querySelector('.mentor-window').getAnimations().every(a => a.playState === 'finished')")

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 360, "height": 640}, service_workers="block", reduced_motion="reduce", color_scheme="dark")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        t.fresh(page)

        print("\n--- 1. Glow questions lead with a technique entry ---")
        got = {a["q"]: a for a in page.evaluate(ASK, GLOW + PAIRING + ["how can I make orange glwo", "how would I make a blue glow", "how do I make orange glow with a wet blend",
                                                                    "what is the weather in paris"])}
        for q in GLOW:
            a = got[q]
            check(f"'{q}': a technique guide or recipe first, no colour pairing", a["kind"] == "answer" and a["tech"] and a["picks"] == 0, a)
        check("an orange glow leads with the glow recipe that turns orange (Fiery red glow)", got["How can I make orange glow"]["key"] == "fiery-red-glow" and got["Orange glow"]["key"] == "fiery-red-glow", got["Orange glow"])
        check("the lead is about the glow, not 'try blue and teal'", "try blue" not in got["Orange glow"]["lead"] and "glow" in got["Orange glow"]["lead"].lower(), got["Orange glow"])
        check("the other glow colours lead with their own recipes", got["how can I make red glow"]["key"] == "fiery-red-glow" and got["green glow effect"]["key"] == "toxic-green-glow", [got["how can I make red glow"], got["green glow effect"]])
        check("'how do I paint a glow' no longer leads with the colour-choice guide", got["how do I paint a glow"]["key"] != "osl-colour-choice", got["how do I paint a glow"])
        check("a typo ('glwo') still answers, and 'how would I' works", got["how can I make orange glwo"]["tech"] and got["how would I make a blue glow"]["key"] == "blue-energy-glow", [got["how can I make orange glwo"], got["how would I make a blue glow"]])
        check("another technique named (wet blend) answers with that technique's guide", got["how do I make orange glow with a wet blend"]["key"] == "wet-blending", got["how do I make orange glow with a wet blend"])

        print("\n--- 2. Colour pairings still lead when asked ---")
        for q in PAIRING:
            check(f"'{q}': still the colour rules", got[q]["kind"] == "colour" and got[q]["type"] == "colour-lab", got[q])
        check("an off-topic question is still 'I do not know'", got["what is the weather in paris"]["kind"] == "none" and got["what is the weather in paris"]["lead"] == "I do not know that yet.", got["what is the weather in paris"])

        print("\n--- 3. The window, 360x640 dark ---")
        open_it(page)
        page.fill(".mentor-input", "How can I make orange glow")
        page.keyboard.press("Enter")
        r = page.locator(".mentor-reply").last
        r.locator(".mentor-lead").wait_for()
        lay = page.evaluate("""() => { const box = [...document.querySelectorAll('.mentor-reply')].pop();
            const taps = [...box.querySelectorAll('.mentor-chip, .mentor-source')].map(c => c.getBoundingClientRect());
            return { sideways: document.documentElement.scrollWidth > innerWidth, small: taps.filter(x => x.height < 44).length, n: taps.length,
                     lead: box.querySelector('.mentor-lead').textContent, cards: box.querySelectorAll('[class*="pick"], [class*="swatch"]').length }; }""")
        check("the reply is the glow recipe's line with a link to it", "try blue" not in lay["lead"] and "glow" in lay["lead"].lower() and lay["n"] >= 1, lay)
        # GC1 (v197): a glow that names a colour now shows its own shades as three paint cards, so this no longer expects none (the colour pairing
        # picks are still absent: the engine's picks stay 0 for these questions, checked above). The cards themselves are tested in test_v197.py.
        check("links 44 px or more, nothing scrolls sideways", lay["small"] == 0 and not lay["sideways"], lay)
        check("the window is dark", page.evaluate("() => matchMedia('(prefers-color-scheme: dark)').matches"))
        check("no page errors", not errors, errors)
        browser.close()

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

main()
