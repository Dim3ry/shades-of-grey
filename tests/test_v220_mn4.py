# MN4 (v220): the audit of Mentor's one-word everyday triggers, kept as a test.
# Several keywords shrink to one common word once filler is dropped ("where to start" -> start, "which colour first" -> first, "painting order" ->
# order, "what to get next" -> next, "how to improve" -> improve, "is it finished" -> finish, "runes" -> run). Before MN4 a question that used
# the word in plain English ("my paint is starting to flake", "the first thing I noticed", "in order to get a smooth coat", "next to green",
# "improve my edge highlighting", "my paint runs") put one of those guides first. Checks the real Mentor (engine, Guides index, data the app
# loads): the plain-English questions go to their own subject's guide (or at least the unrelated guide is gone from the top three), the
# questions where the word IS the topic still get their guide, and a few words the audit found right (stop, better, use, enough, between,
# right, work) still work.
# Not asserted, because the audit left them: "the model pieces won't stick together" and "I don't have the right paint" (see the pull request).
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
PLAIN = [
    # start used as a plain verb about the paint
    ("my paint is starting to flake off", {"fix-peeling-paint"}, 1, {"order-of-painting", "first-model-steps"}),
    ("the primer started peeling after a week", {"fix-peeling-paint"}, 1, {"order-of-painting", "first-model-steps"}),
    ("the paint starts to dry on my brush", {"paint-drying-too-fast"}, 2, {"order-of-painting", "first-model-steps"}),
    ("my brush starts to split at the tip", {"split-or-hooked-brush-tips"}, 1, {"order-of-painting"}),
    # first used as "the first thing", "the first use"
    ("the first thing I noticed was flaking paint", {"fix-peeling-paint"}, 1, {"first-model-steps", "essential-first-colours"}),
    ("why does my brush go splayed after the first use", {"brush-care", "choosing-brushes"}, 2, {"first-model-steps", "essential-first-colours"}),
    # order used as "in order to" and as "to order"
    ("I want to order some brushes, which size", {"brush-size"}, 1, {"order-of-painting"}),
    ("can I order paints from the shop in a different colour", {"choosing-paints"}, 1, {"order-of-painting"}),
    ("in order to get a smooth coat should I thin my paint", {"thinning-paint"}, 1, set()),
    # next used as "next to"
    ("what colour goes next to green", {"painting-green"}, 1, {"what-to-upgrade-first"}),
    ("how do I paint next to a metal edge", {"drybrushing-edges", "edge-highlighting"}, 1, {"what-to-upgrade-first"}),
    # improve used with a subject of its own
    ("how can I improve my edge highlighting", {"edge-highlighting"}, 1, {"improving-your-painting"}),
    ("how do I improve my blending", {"blending-methods"}, 2, {"improving-your-painting"}),
    ("how to improve my brush control", {"brush-control"}, 1, {"improving-your-painting"}),
    ("how do I improve paint coverage", {"two-thin-coats"}, 1, {"improving-your-painting"}),
    # finish as a noun
    ("the finish on my varnish looks cloudy", {"varnishing"}, 1, {"knowing-when-to-stop"}),
    ("how do I get a smooth finish with my paint", set(), 0, {"knowing-when-to-stop", "finishing-touches"}),
    # run as "my paint runs", not "runes"
    ("will my paint run if I varnish", {"varnishing"}, 1, {"glowing-runes"}),
    ("my paint runs down the model", set(), 0, {"glowing-runes"}),
    ("my paint runs", set(), 0, {"glowing-runes"}),
    # words the audit found right: they must keep working
    ("how do I stop my brush leaving hairs in the paint", {"painting-hair"}, 1, {"knowing-when-to-stop"}),
    ("how can I stop my paint drying on the palette", {"dry-palette"}, 1, {"knowing-when-to-stop"}),
    ("how do I stop getting paint on my fingers", set(), 0, {"knowing-when-to-stop"}),
    ("which is better a wash or a glaze", {"wash-vs-glaze"}, 1, set()),
    ("is it better to prime black or white", {"choosing-primer-colour"}, 1, set()),
    ("how do I use a wet palette", {"wet-palette"}, 1, set()),
    ("can I use old paint that has separated", {"reviving-old-paint"}, 1, set()),
    ("is my paint thin enough", {"thinning-paint"}, 1, set()),
    ("should I wait between coats", {"waiting-between-coats"}, 1, set()),
    ("is this the right brush size", {"brush-size"}, 1, set()),
    ("why does my wash not work", {"when-washes-work"}, 1, set()),
]

# (question, guides that are a right answer, how many places to look in): the word IS the topic
TOPIC = [
    ("when should I stop painting", {"knowing-when-to-stop"}, 1),
    ("where do I start", {"first-sessions-path"}, 3),
    ("how do I start painting", {"first-model-steps", "order-of-painting"}, 2),
    ("how do I start thinning paint", {"thinning-paint"}, 1),
    ("what should I paint first", {"first-model-steps", "order-of-painting"}, 2),
    ("what are the first colours I should buy", {"essential-first-colours"}, 3),
    ("my first model", {"first-model-steps"}, 1),
    ("what order should I paint in", {"order-of-painting"}, 1),
    ("what order should I weather in", {"weathering-order"}, 1),
    ("what should I learn next", {"skill-roadmap"}, 1),
    ("what to get next", {"what-to-upgrade-first"}, 1),
    ("how do I improve my painting", {"improving-your-painting"}, 1),
    ("what should I improve on this mini", {"improving-your-painting", "asking-for-critique"}, 2),
    ("how can I get better at painting faces", {"improving-your-painting"}, 3),
    ("how do I finish a model", {"finishing-touches"}, 1),
    ("how do I finish an army", {"finishing-an-army"}, 1),
    ("glossy finish on my model", {"selective-gloss"}, 1),
    ("how do I paint runes", {"glowing-runes"}, 1),
    ("glowing runes", {"glowing-runes"}, 1),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_function("() => typeof settings === 'object'")
    ask = lambda q: page.evaluate(ASK, q)

    for q, right, places, wrong in PLAIN:
        a = ask(q)
        top = a["keys"][:3]
        ok = (not right or bool(right & set(a["keys"][:places]))) and not (wrong & set(top))
        what = (f"its own subject in the first {places}" if right else "") + (" and " if right and wrong else "") + (f"none of {sorted(wrong)} in the top three" if wrong else "")
        check(f'"{q}": {what}', ok, a)

    for q, right, places in TOPIC:
        a = ask(q)
        check(f'"{q}": the word is the topic, so {sorted(right)} in the first {places}', bool(right & set(a["keys"][:places])), a)

    check("no page errors", not errors, errors)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
