# MN5 (v222): the audit of three everyday words Mentor read the wrong way, kept as a test: "together", "back" and the phrase "right paint".
# MN4 (v220) left them because the fix is in the data, not the engine. Before MN5:
#   "the model pieces won't stick together" put two colour guides first (their keywords hold "together", as in "colours that go together");
#   "how do I get back into painting" put the over-highlighting guide first (its title ends in "glazing back") and hobby burnout second;
#   "which is the right paint for armour" put the colour-judging guide first (its keyword is "is this colour right"), and the same for most
#   "right paint" questions.
# Now a few synonym groups (knowledge-base/extras/beginner-synonyms.json) read "pieces stick together" as glue, "get back into" as resume
# and "right paint" as one plain phrase. Checks the real Mentor (engine, Guides index, data the app loads): the everyday questions go to their
# own guide, the questions where the word IS the topic still do, and the questions that were already right stay right.
# Not asserted, because the audit left them (see the pull request): colour guides still sit second for "put the pieces together", and
# "the right paint to use on metal" now gives the mixing guide first (the colour-judging guide is gone from its top three).
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/index.html" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

ASK = """(q) => { const a = MinifolioMentor.mentorAnswer(q, { index: knowledgeIndex(), paints: [], tips: typeof MENTOR_TIPS === 'undefined' ? [] : MENTOR_TIPS });
    return { kind: a.kind, keys: (a.sources || []).map(s => s.key) }; }"""

# (question, guides that are a right answer, how many places to look in, guides that must not be in the top three)
EVERYDAY = [
    # together: pieces that won't stick (glue), not colours that go together
    ("the model pieces won't stick together", {"gluing-strong-joints", "choosing-glue"}, 1, {"choosing-a-colour-scheme"}),
    ("the model parts don't stick together", {"gluing-strong-joints", "choosing-glue", "gluing-painted-parts"}, 1, {"choosing-a-colour-scheme"}),
    ("my plastic parts won't stick together", {"gluing-strong-joints", "choosing-glue", "gluing-painted-parts", "soft-plastic-figures"}, 2, {"choosing-a-colour-scheme"}),
    ("put the pieces together", {"building-your-first-kit"}, 1, set()),
    ("how do I put a squad together quickly", {"simplifying-for-squads"}, 1, set()),
    ("the bristles of my brush stick together", {"choosing-brushes", "brush-care"}, 1, {"gluing-strong-joints", "choosing-glue"}),
    ("my paint layers stick together", {"layering"}, 1, {"gluing-strong-joints", "choosing-glue"}),
    # back: getting back into the hobby, not "glazing back"
    ("how do I get back into painting", {"hobby-burnout"}, 1, {"over-highlight-then-glaze"}),
    ("how do I get back to painting after a break", {"hobby-burnout"}, 1, {"over-highlight-then-glaze"}),
    ("how do I go back to painting my army", {"hobby-burnout"}, 1, set()),
    ("I want to get back into the hobby", {"hobby-burnout"}, 2, {"over-highlight-then-glaze"}),
    ("go back to a paint I stripped", {"stripping-paint"}, 1, {"over-highlight-then-glaze"}),
    ("how do I paint the back of a shield", {"painting-shields"}, 1, set()),
    ("my brush tip keeps bending back", {"choosing-brushes"}, 1, set()),
    # right paint: "the right paint" as everyday words, not the colour-judging guide
    ("which is the right paint for armour", {"crisp-armour-method"}, 1, {"judging-colours-in-context"}),
    ("what is the right paint for a beginner", {"first-model-steps", "picking-models-to-paint"}, 2, {"judging-colours-in-context"}),
    ("is this the right paint for priming", {"choosing-primer-colour"}, 1, {"judging-colours-in-context"}),
    ("the right paint to use on metal", {"nmm-basics"}, 2, {"judging-colours-in-context"}),
    ("what are the right paints for skin", {"skin", "mixing-skin-tones"}, 1, {"judging-colours-in-context"}),
    ("I don't have the right paint", {"mixing-colour-steps"}, 1, {"judging-colours-in-context"}),
]

# (question, guides that are a right answer, how many places to look in): the word IS the topic
TOPIC = [
    ("which colours go together", {"colour-harmony-by-mixing", "colour-wheel-harmonies"}, 2),
    ("how do I tie my army together with colour", {"unify-army-colours"}, 1),
    ("what paints go together", {"choosing-paints", "using-colour-lab"}, 2),
    ("how do I glue the kit together", {"building-your-first-kit", "gluing-strong-joints"}, 2),
    ("how do I paint a hollow back on a model", {"hollow-backs-and-pin-marks"}, 1),
    ("how do I knock back a highlight", {"over-highlight-then-glaze", "fix-too-bright-highlights"}, 2),
    ("how do I knock back the shine", {"tiny-shine-points", "fix-shiny-finish"}, 2),
    ("is this colour right", {"judging-colours-in-context"}, 1),
    ("how do I know I have the right colour", {"judging-colours-in-context"}, 1),
    ("this colour looks right but the model looks wrong", {"judging-colours-in-context"}, 1),
    ("which is the right brush for edges", {"choosing-brushes"}, 1),
    ("which is the right glue for plastic", {"choosing-glue"}, 1),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_function("() => typeof settings === 'object'")
    ask = lambda q: page.evaluate(ASK, q)

    for q, right, places, wrong in EVERYDAY:
        a = ask(q)
        ok = bool(right & set(a["keys"][:places])) and not (wrong & set(a["keys"][:3]))
        what = f"its own subject in the first {places}" + (f" and none of {sorted(wrong)} in the top three" if wrong else "")
        check(f'"{q}": {what}', ok, a["keys"][:4])

    for q, right, places in TOPIC:
        a = ask(q)
        check(f'"{q}": the word is the topic, so {sorted(right)} in the first {places}', bool(right & set(a["keys"][:places])), a["keys"][:4])

    check("no page errors", not errors, errors)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
