"""PH3 (v208): two new photo guides, two additions, the See also links and the Mentor questions. New behaviour only.
1. "Photographing a unit or whole army" and "Photographing shiny, dark, pale and glowing models" sit in Tools and prep, group
   "Varnish, display and photos", and open with every step.
2. The phone guide has the four lens and portrait steps after the "keep the phone still" step; the editing guide starts with the
   phone editor step; the dropped zoom/shutter-only text is absent.
3. Related (See also) links work in both directions as listed.
4. Mentor answers each approved question with the right guide first or second; the army question points at the army guide.
5. A new guide opens from a Mentor source link. No em dashes in the new text. No page errors."""
import os, sys
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v24 as t
from launch_helpers import wait_settled, tap_tab

GROUP = "Varnish, display and photos"
ARMY, TRICKY, PHONE, EDIT, MODELS = "photographing-an-army", "photographing-tricky-finishes", "photos-with-a-phone", "editing-model-photos", "photographing-models"
QUESTIONS = [
    ("how do i photograph my whole army", ARMY, "first"),
    ("how do i fit my whole army in one photo", ARMY, "top2"),
    ("the back row of my army photo is blurry", ARMY, "top2"),
    ("how should i line up models for a group photo", ARMY, "top2"),
    ("my army photo is darker at the edges", ARMY, "top2"),
    ("how do i photograph a unit", ARMY, "top2"),
    ("why does metal look grey in my photos", TRICKY, "top2"),
    ("white glare spots on my model in photos", TRICKY, "top2"),
    ("how do i photograph a glow effect", TRICKY, "top2"),
    ("my black model looks grey in photos", TRICKY, "top2"),
    ("my white model looks dull in pictures", TRICKY, "top2"),
    ("should i use portrait mode for minis", PHONE, "top2"),
    ("which phone lens should i use for models", PHONE, "top2"),
    ("my phone keeps switching lens close up", PHONE, "top2"),
    ("how do i edit model photos on my phone", EDIT, "top2"),
]
ASK = """(qs) => { const ix = knowledgeIndex(); return qs.map((q) => { const a = MinifolioMentor.mentorAnswer(q, { index: ix, paints: [], tips: MENTOR_TIPS });
    return { kind: a.kind, keys: (a.sources || []).map((s) => s.key) }; }); }"""
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def open_entry(page, key):
    page.evaluate("() => { settings.tab = 'dashboard'; }")
    tap_tab(page, "guides")
    page.evaluate("() => { Object.assign(guidesState, { view: 'home', cat: '', key: '', kind: '', query: '' }); renderGuides(); }")
    wait_settled(page)
    page.click('.guides-cats [data-cat="tools-prep"]')
    page.click(f'.guides-main [data-group="{page.evaluate("(k) => guidePlace(knowledgeIndex().get(k)).group", key)}"]')
    page.click(f'.guides-main .guides-row[data-guide="{key}"]')
    page.wait_for_selector(".guides-entry")

def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block", reduced_motion="reduce")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.on("dialog", lambda d: (errors.append("dialog: " + d.message), d.dismiss()))
        t.fresh(page)
        info = page.evaluate("""() => { const o = {}; for (const k of ['photographing-an-army', 'photographing-tricky-finishes', 'photos-with-a-phone', 'editing-model-photos', 'photographing-models', 'photos-for-the-editor']) {
            const e = knowledgeIndex().get(k); o[k] = e && { title: e.title, category: e.category, group: guidePlace(e).group, body: e.body, related: e.related || [], keywords: e.keywords || [], text: [e.title, e.summary, ...e.body].join(' ') }; } return o; }""")
        for k, n in ((ARMY, 7), (TRICKY, 8)):
            e = info[k]
            check(f"{k}: Tools and prep, group '{GROUP}', {n} steps", e and e["category"] == "tools-prep" and e["group"] == GROUP and len(e["body"]) == n, e and (e["category"], e["group"], len(e["body"])))
        check("no em or en dashes in the new guides", all("\u2014" not in info[k]["text"] and "\u2013" not in info[k]["text"] for k in (ARMY, TRICKY)))
        ph = info[PHONE]["body"]
        i = next(n for n, b in enumerate(ph) if b.startswith("Keep the phone still"))
        check("phone guide: four new steps right after 'Keep the phone still'", ph[i + 1].startswith("Use the main 1x lens.") and ph[i + 2].startswith("Turn off portrait mode.")
              and ph[i + 3].startswith("If the phone switches") and ph[i + 4].startswith("Leave HDR on auto."), [b[:30] for b in ph[i:i + 5]])
        check("phone guide: new keywords, no 'ADDITION' marker", "portrait mode" in info[PHONE]["keywords"] and "hazy photos" in info[PHONE]["keywords"] and "ADDITION" not in info[PHONE]["text"])
        ed = info[EDIT]
        check("editing guide: the phone editor step comes first", ed["body"][0].startswith("You don't need a computer.") and "edit photos on my phone" in ed["keywords"] and "ADDITION" not in ed["text"], ed["body"][0][:40])
        rel = lambda a, b: b in info[a]["related"]
        pairs = [(MODELS, ARMY), (MODELS, TRICKY), (PHONE, TRICKY), (EDIT, TRICKY), (ARMY, MODELS), (TRICKY, MODELS), (TRICKY, ARMY)]
        check("Related links as listed, both ways", all(rel(a, b) for a, b in pairs), [(a, b) for a, b in pairs if not rel(a, b)])
        check("photos-for-the-editor is unchanged", info["photos-for-the-editor"]["related"] == ["photographing-models", "editing-model-photos", "photos-with-a-phone"] and len(info["photos-for-the-editor"]["body"]) == 6)
        # links open in both directions
        open_entry(page, ARMY)
        got = page.evaluate("() => ({ key: document.querySelector('.guides-entry').dataset.key, text: document.querySelector('.guides-entry').innerText })")
        check("army guide opens with its steps", got["key"] == ARMY and all(b in got["text"] for b in info[ARMY]["body"]))
        open_entry(page, TRICKY)
        got = page.evaluate("() => ({ key: document.querySelector('.guides-entry').dataset.key, text: document.querySelector('.guides-entry').innerText })")
        check("tricky finishes guide opens with its steps", got["key"] == TRICKY and all(b in got["text"] for b in info[TRICKY]["body"]))
        page.locator(f'.guides-related [data-related="{ARMY}"]').click()
        page.wait_for_selector(f'.guides-entry[data-key="{ARMY}"]')
        check("the Related link from tricky finishes opens the army guide", page.locator(f'.guides-entry[data-key="{ARMY}"]').count() == 1)
        got = page.evaluate(ASK, [q for q, _, _ in QUESTIONS])
        for (q, want, how), a in zip(QUESTIONS, got):
            keys = a["keys"][:1] if how == "first" else a["keys"][:2]
            check(f"'{q}' finds {want} ({how})", a["kind"] == "answer" and want in keys, a)
        page.click("#mentor-button")
        page.wait_for_selector(".mentor-window")
        page.fill(".mentor-input", "how do i photograph my whole army")
        page.keyboard.press("Enter")
        reply = page.locator(".mentor-reply").last
        reply.locator(".mentor-source").first.wait_for()
        reply.locator(".mentor-source").first.click()
        page.wait_for_selector(f'.guides-entry[data-key="{ARMY}"]')
        check("the army guide opens from a Mentor source link", True)
        check("no page errors or pop-ups", not errors, errors)
        browser.close()
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

if __name__ == "__main__":
    main()
