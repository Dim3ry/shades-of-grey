"""FS1 (v210): the Bugs and ideas card lost its "Who reads it" fold; About has a Statement heading above the independence note."""
import os, sys
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from launch_helpers import quiet, tap_tab, leave_launch
import test_v31 as t
import test_v42 as w

URL = t.URL
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def more_page(page, name):
    tap_tab(page, "settings"); quiet(page)
    page.click(f'#more-seg button[data-page="{name}"]'); quiet(page)

with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme in ("dark", "light"):
        for width in (320, 360, 390):
            ctx = b.new_context(viewport={"width": width, "height": 800}, color_scheme=scheme)
            page = ctx.new_page()
            popups = []
            page.on("dialog", lambda d: (popups.append(d.message), d.dismiss()))
            w.load(page, paints=[], recipes=[], units=t.UNITS)
            tag = f"{width}px {scheme}: "
            more_page(page, "updates")
            card = page.locator("#view-updates .layout-side")
            check(tag + "no Who reads it, no fold", "Who reads it" not in card.inner_text() and page.locator('[aria-controls="more-feedback"]').count() == 0)
            check(tag + "card keeps title, line and button",
                  card.locator("h2").inner_text() == "Bugs and ideas" and page.locator("#feedback-explain").is_visible()
                  and page.text_content("#feedback-explain") == "About 2 minutes." and page.locator("#feedback-link").inner_text() == "Give feedback")
            if width == 390 and scheme == "dark":
                href = page.get_attribute("#feedback-link", "href") or ""
                check("Give feedback still points at the form link", href.startswith("https://tally.so/r/") and page.get_attribute("#feedback-link", "target") == "_blank", href)
            check(tag + "no sideways scroll", page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
            more_page(page, "about")
            hs = page.evaluate("""() => { const hs = [...document.querySelectorAll('#view-about .about-card h2')]; const r = document.getElementById('about-rights');
                const st = hs.find(h => h.textContent === 'Statement'); const ab = hs.find(h => h.textContent === 'About'); const cs = e => getComputedStyle(e);
                return { found: !!st, before: !!st && !!(st.compareDocumentPosition(r) & Node.DOCUMENT_POSITION_FOLLOWING), next: st && st.nextElementSibling === r,
                         same: !!st && ['fontSize','fontWeight','color','marginTop'].every(k => cs(st)[k] === cs(ab)[k]) }; }""")
            check(tag + "About: Statement heading sits right above the note, styled like About", hs["found"] and hs["before"] and hs["next"] and hs["same"], hs)
            check(tag + "no sideways scroll on About", page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"))
            check(tag + "no pop-ups", not popups, popups)
            ctx.close()
    b.close()
print(f"{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
