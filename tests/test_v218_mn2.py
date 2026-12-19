# MN2 (v218): Mentor no longer answers "how do I stop my paint going streaky?" with the "Knowing when to stop" guide.
# The word "stop" there means prevent. Checks the ten questions from the chunk through the real Mentor (the engine, the Guides index and the data
# the app loads): the streaky, brush marks, pooling and peeling questions get their own subject's guide first or second, the "stop guide" is not
# among their answers, and the genuine "when to stop" questions still get it first. Also one more "stop ..." question (a model toppling) and one
# question that names the thing being stopped through its asked-as phrase (obsessing over mistakes), so the rule is shown to be general.
# "stop paint streaking" is only checked for NOT getting the stop guide: its first answer is still a weathering guide about streaks, because the
# synonym list reads "streaky" as "patchy" but not "streaking" (a data change, left for a follow-up).
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/index.html" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

STOP = "knowing-when-to-stop"
ASK = """(q) => { const a = MinifolioMentor.mentorAnswer(q, { index: knowledgeIndex(), paints: [], tips: typeof MENTOR_TIPS === 'undefined' ? [] : MENTOR_TIPS });
    return { kind: a.kind, keys: (a.sources || []).map(s => s.key) }; }"""

# (question, the guides that are a right answer when first or second, or None)
SUBJECT = [
    ("How do I stop my paint going streaky?", {"base-coating"}),
    ("how to stop paint going streaky", {"base-coating"}),
    ("my paint goes streaky", {"base-coating", "two-thin-coats", "poor-coverage-paints"}),
    ("paint is streaky how do i fix it", {"base-coating"}),
    ("how do I stop brush marks", {"base-coating"}),
    ("how do I stop my paint pooling", {"fix-wash-tide-marks"}),
    ("how do I stop paint peeling", {"fix-peeling-paint"}),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_function("() => typeof settings === 'object'")
    ask = lambda q: page.evaluate(ASK, q)

    for q, right in SUBJECT:
        a = ask(q)
        check(f'"{q}": its own subject first or second', bool(right & set(a["keys"][:2])), a)
        if "stop" in q.lower():
            check(f'"{q}": not the "when to stop" guide', STOP not in a["keys"], a)

    a = ask("stop paint streaking")
    check('"stop paint streaking": not the "when to stop" guide', a["kind"] == "answer" and STOP not in a["keys"], a)

    for q in ["when should I stop painting", "when do I stop adding highlights"]:
        a = ask(q)
        check(f'"{q}": still the "when to stop" guide, first', a["keys"][:1] == [STOP], a)
    a = ask("where do I stop with weathering")
    check('"where do I stop with weathering": the "when to stop" guide is still an answer', STOP in a["keys"], a)

    a = ask("stop model toppling")
    check('"stop model toppling": its own guide, not the "when to stop" guide', a["keys"][:1] == ["fix-loose-joints"] and STOP not in a["keys"], a)
    a = ask("how do i stop obsessing over tiny mistakes")
    check('"how do i stop obsessing over tiny mistakes": the perfectionism guide first', a["keys"][:1] == ["beating-perfectionism"], a)

    check("no page errors", not errors, errors)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
