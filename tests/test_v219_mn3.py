# MN3 (v219): Mentor reads "streaking" the same as "streaky", so "stop paint streaking" finds the painting guides.
# Before, "streaky" was a variant of "patchy" in the synonym list but "streaking" was not, so "stop paint streaking" and "why is my paint streaking"
# went first to a weathering guide about rust and grime streaks. Checks the real Mentor (engine, Guides index, data the app loads): the streaking
# questions get a painting guide first or second, the questions that already worked still do, and the rust streak questions still get the
# rust and grime streaks guide first. "streaks in my paint" is only checked for getting the poor coverage guide in its top three (its first
# answer is still the grime guide, because the plain word "streaks" was left out of the synonym on purpose: adding it sent the rust questions astray).
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/index.html" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

PAINT = {"base-coating", "two-thin-coats", "poor-coverage-paints"}
RUST = "streaking-grime-and-rust"
ASK = """(q) => { const a = MinifolioMentor.mentorAnswer(q, { index: knowledgeIndex(), paints: [], tips: typeof MENTOR_TIPS === 'undefined' ? [] : MENTOR_TIPS });
    return { kind: a.kind, keys: (a.sources || []).map(s => s.key) }; }"""

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_function("() => typeof settings === 'object'")
    ask = lambda q: page.evaluate(ASK, q)

    for q in ["stop paint streaking", "paint is streaking", "why is my paint streaking", "streaky paint", "paint dries streaky"]:
        a = ask(q)
        check(f'"{q}": a painting guide (base coating, two thin coats or poor coverage) first or second, and not the rust guide first',
              bool(PAINT & set(a["keys"][:2])) and a["keys"][:1] != [RUST], a)

    a = ask("streaks in my paint")
    check('"streaks in my paint": the poor coverage guide is in the top three', "poor-coverage-paints" in a["keys"][:3], a)

    for q in ["rust streaks on tank", "how do I paint rust streaks"]:
        a = ask(q)
        check(f'"{q}": the rust and grime streaks guide, first', a["keys"][:1] == [RUST], a)

    check("no page errors", not errors, errors)
    b.close()

print("\n%d failed" % len(failed))
sys.exit(1 if failed else 0)
