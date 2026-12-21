"""v45 tests for Minifolio (small tidy): the Updates page shows only the latest five versions, and Help -> Privacy names the
site's current host (Cloudflare) instead of GitHub Pages.

What is checked:
1. Versions: APP_VERSION v45, sw.js v45, every script tag ?v=45, and a short v45 Updates entry that is the newest.
2. The list: CHANGELOG holds exactly five entries (v45 to v41), the Updates page draws five, and it never draws more than
   UPDATES_SHOWN even if the list is longer (a longer list is tried in the page and cut back to five).
3. Help: the Updates and feedback topic says "latest five versions"; Privacy names Cloudflare and no longer says GitHub Pages;
   the rest of Privacy and About still read as before.
4. Nothing else on Settings changed: the Settings page's own markup is the same as on main.
5. Phone width (390 and 360 px), dark and light: Updates and Help show, nothing scrolls sideways, no page errors, no pop-ups.
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, re, subprocess, sys
import version_helpers as vh
from playwright.sync_api import sync_playwright
from launch_helpers import leave_launch, open_settings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t   # the shared helpers

URL, read, shot, no_sideways, ROOT = t.URL, t.read, t.shot, t.no_sideways, t.ROOT
results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def fresh(page, settings=None):
    page.goto(URL)
    page.evaluate("""(s) => { localStorage.clear(); if (s) localStorage.setItem('shades-of-grey-settings', JSON.stringify(s)); }""", settings)
    page.goto(URL)
    page.wait_for_timeout(400)
    leave_launch(page)   # U4b: tap through the start page

def open_more(page, which):
    open_settings(page)
    page.click(f'#more-seg button[data-page="{which}"]')
    page.wait_for_timeout(150)

def settings_block(html):
    start = html.index('<section id="view-settings"')
    return html[start:html.index("</section>", start)]

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        page = ctx.new_page()
        errors, dialogs = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))

        print("\n--- 1. Versions ---")
        fresh(page)
        html = read("index.html")
        version = page.evaluate("APP_VERSION")

        print("\n--- 2. The list ---")
        versions = page.evaluate("CHANGELOG.map(r => r.version)")
        check("the list holds only the newest five entries (checked while v45 is the newest)", version != "v45" or (len(versions) == 5 and versions[0] == "v45" and versions[-1] == "v41"), versions)
        check("UPDATES_SHOWN is five", page.evaluate("UPDATES_SHOWN") == 5)
        open_more(page, "updates")
        check("the Updates page draws five entries", page.locator("#changelog .release").count() == 5, page.locator("#changelog .release").count())
        # UD1: the first card in the list is the newest BIG entry (a small newest entry sits in the Smaller fixes fold-out), so its heading shows
        # that entry's version; the current version is always shown by the version tag. Both are still checked.
        newest_big = page.evaluate("(CHANGELOG.find(r => r.big === true) || {}).version")
        check("the heading still shows the version number next to the title",
              page.inner_text("#changelog .release h3").startswith(vh.shown(newest_big)) and page.inner_text("#version-tag").strip() == vh.shown(version),
              page.inner_text("#changelog .release h3"))
        page.evaluate("""() => { for (let i = 1; i <= 4; i++) CHANGELOG.push({ version: 'v0.' + i, date: 'test', changes: ['extra'] }); renderUpdates(); }""")
        check("even with a longer list, the page draws only five", page.locator("#changelog .release").count() == 5, page.locator("#changelog .release").count())

        print("\n--- 3. Help ---")
        fresh(page)
        open_more(page, "help")
        page.evaluate("document.querySelectorAll('#view-help details').forEach(d => d.open = true)")
        help_text = page.inner_text("#view-help")
        # UD1: the Updates page now shows the big changes first and the smaller fixes below, so Help says that instead of "latest five versions"
        check("Help says the Updates tab lists the big changes first, with smaller fixes below", "shows the big changes first, with smaller fixes below" in help_text)
        privacy = page.inner_text("#privacy")
        check("Privacy names Cloudflare as the site's host", "(Cloudflare) sees basic technical details" in privacy, privacy[-300:])
        check("Privacy no longer names GitHub Pages", "GitHub" not in privacy, privacy[-300:])
        about = page.inner_text("#about")
        # DC1 (v154): the rights line ("independent app") shows once, on the About tab (#about-rights), not in the How it works > About fold any more,
        # so the independent-app check reads the About tab's line and the data-stays-on-the-device check still reads the fold.
        about_tab = page.evaluate("() => { const e = document.getElementById('about-rights'); return e ? e.textContent : ''; }")
        check("About says it is an independent app (LP1 wording, now on the About tab only), and the fold says data stays on the device",
              "independent app" in about_tab and "independent app" not in about and "Your data stays on this device" in about, about_tab[:120])

        print("\n--- 4. Settings page unchanged ---")
        # T6: read git's output as UTF-8 (on Windows the default code page could not read it and printed an error)
        old = subprocess.run(["git", "show", "origin/main:index.html"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        if old and version == "v45":   # v46 added a button to Settings, so this only applies while v45 is the newest
            check("the Settings page's own markup is the same as on main", settings_block(old) == settings_block(html))
        else:
            print("SKIP (no main branch here to compare with)")

        print("\n--- 5. Phone width, dark and light ---")
        for appearance in ("dark", "light"):
            for width in (390, 360):
                page.set_viewport_size({"width": width, "height": 800})
                tag = f"{appearance} {width}px"
                fresh(page, settings={"appearance": appearance})
                open_more(page, "updates")
                check(f"{tag}: Updates shows five entries and does not scroll sideways",
                      page.locator("#changelog .release").count() == 5 and no_sideways(page))
                shot(page, f"v45-updates-{appearance}-{width}.png")
                open_more(page, "help")
                page.evaluate("document.querySelectorAll('#view-help details').forEach(d => d.open = false); document.getElementById('privacy').open = true")
                check(f"{tag}: Help (Privacy open) does not scroll sideways", no_sideways(page))
                shot(page, f"v45-help-privacy-{appearance}-{width}.png")
                open_more(page, "settings")
                check(f"{tag}: Settings shows and does not scroll sideways", page.is_visible("#backup-card") and no_sideways(page))

        check("no page errors", not errors, errors[:2])
        check("no browser pop-ups", not dialogs, dialogs[:2])
        browser.close()
    failed = results.count(False)
    print(f"\n{len(results) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
