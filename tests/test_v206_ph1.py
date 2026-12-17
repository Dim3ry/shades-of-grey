"""PH1 (v206; PH3 v208 added one step to the editing guide, so its count is 9 now): a new Guides entry, "Photographing your models for the editor", sits in Tools and prep, group "Varnish, display and photos".
It opens, has six short steps, no em dashes, and the existing photo guides are untouched.
Set SOG_SHOTS to a folder to also save 390 and 360 px screenshots there (nothing is written otherwise)."""
import os, sys
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t
from launch_helpers import wait_settled, tap_tab

SHOTS = os.environ.get("SOG_SHOTS")
KEY, GROUP = "photos-for-the-editor", "Varnish, display and photos"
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
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.on("dialog", lambda d: (errors.append("dialog: " + d.message), d.dismiss()))
        t.load(page, launch=True, settings={"tab": "guides", "examplesChecked": True})
        info = page.evaluate("""(k) => { const e = knowledgeIndex().get(k); const o = guidePlace(e);
            const all = [...knowledgeIndex().entries].filter(x => x.kind === 'guide');
            return { title: e.title, category: e.category, group: o.group, body: e.body, text: [e.title, e.summary, ...e.body].join(' '),
                     titles: all.filter(x => x.title === e.title).length }; }""", KEY)
        check("it sits in Tools and prep, in the photos group", info["category"] == "tools-prep" and info["group"] == GROUP, info)
        check("about six short steps", len(info["body"]) == 6 and all(len(b) < 330 for b in info["body"]), [len(b) for b in info["body"]])
        check("no em dashes (or en dashes) and no banned words", "\u2014" not in info["text"] and "\u2013" not in info["text"] and "Mentor" not in info["text"] and "Compendium" not in info["text"])
        check("it names the Select tool, Brush and Rubber", all(w in info["text"] for w in ("Select", "Brush", "Rubber")))
        check("the title is unique among guides", info["titles"] == 1, info["titles"])
        open_entry(page, KEY)
        got = page.evaluate("() => { const e = document.querySelector('.guides-entry'); return { key: e.dataset.key, title: e.querySelector('h3').textContent, text: e.innerText }; }")
        check("it opens with its title and every step", got["key"] == KEY and got["title"] == info["title"] and all(b in got["text"] for b in info["body"]), got["title"])
        old = page.evaluate("""() => ['photographing-models', 'photos-with-a-phone', 'editing-model-photos'].map(k => { const e = knowledgeIndex().get(k); return [k, e.title, e.body.length]; })""")
        check("the three older photo guides are still there", old == [["photographing-models", "Photographing your models", 8], ["photos-with-a-phone", "Photographing models with just a phone", old[1][2]], ["editing-model-photos", "Editing model photos", 9]], old)
        for w, h in ((390, 844), (360, 740)):
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(150)
            check(f"no sideways scroll at {w} px", page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True)
                page.screenshot(path=os.path.join(SHOTS, f"ph1_{w}.png"))
        check("no page errors or pop-ups", errors == [], errors)
        browser.close()
    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1

if __name__ == "__main__":
    sys.exit(main())
