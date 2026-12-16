# NAV1 (v199): Guides move into Painting (the fifth tab), Tools becomes Settings (with a gear), Colour and Palette tab names, Stage colours.
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright

URL = "http://localhost:%s/" % os.environ.get("SOG_PORT", "8765")
failed = []
def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or extra == "" else "  -> " + str(extra)))
    if not ok: failed.append(name)

ROW = """(sel) => { const seg = document.querySelector(sel), w = window.innerWidth;
    const bs = [...seg.querySelectorAll('button')].map(b => { const r = b.getBoundingClientRect(); return { t: b.textContent.trim(), l: r.left, r: r.right, w: r.width, h: r.height }; });
    return { bs, fits: seg.scrollWidth <= seg.clientWidth + 1, inside: bs.every(x => x.l >= 0 && x.r <= w), tap: bs.every(x => x.w >= 44 && x.h >= 44),
             page: document.documentElement.scrollWidth <= w + 1 }; }"""

def start(b, width, scheme, hash_="", seed=None):
    page = b.new_page(viewport={"width": width, "height": 800}, color_scheme=scheme, service_workers="block")
    page.on("pageerror", lambda e: errors.append(str(e)))
    # the saved settings are put in before the app's own code runs (once per tab), so nothing the app saves while closing can overwrite them
    page.add_init_script(
        "(function () { try { if (!sessionStorage.getItem('seeded')) { localStorage.clear(); var s = %s; if (s) localStorage.setItem('shades-of-grey-settings', JSON.stringify(s)); sessionStorage.setItem('seeded', '1'); } } catch (e) {} })();" % json.dumps(seed))
    page.goto(URL + hash_)
    page.wait_for_function("() => window.minifolioStarted === true")
    page.wait_for_timeout(500)
    return page

errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for width, scheme in ((390, "dark"), (360, "light"), (320, "dark")):
        print(f"\n--- {width} px, {scheme} ---")
        page = start(b, width, scheme, "#recipes")
        r = page.evaluate(ROW, "#recipe-seg")
        check(f"{width}: the Painting tabs read Recipes, Schemes, Colour, Palette, Guides", [x["t"] for x in r["bs"]] == ["Recipes", "Schemes", "Colour", "Palette", "Guides"], [x["t"] for x in r["bs"]])
        check(f"{width}: all five show with no swiping, inside the screen", r["fits"] and r["inside"], r)
        check(f"{width}: every tab is 44 px or more each way, and the page does not scroll sideways", r["tap"] and r["page"], r)
        page.click('#recipe-seg [data-view="guides"]'); page.wait_for_timeout(300)
        check(f"{width}: the Guides tab shows the library, and Painting stays lit",
              page.is_visible("#guides-view") and page.is_visible("#compendium-body input") and page.get_attribute('.tabs [data-tab="recipes"]', "aria-current") == "page"
              and page.get_attribute('#recipe-seg [data-view="guides"]', "aria-selected") == "true")
        check(f"{width}: Guides has no sideways scroll", page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"))
        if width == 320:
            page.close(); continue
        page.close()

        page = start(b, width, scheme, "#settings")
        check(f"{width}: the Settings page is headed Settings and opens on Settings",
              page.inner_text("#more-title").strip() == "Settings" and page.get_attribute('#more-seg [data-page="settings"]', "aria-selected") == "true" and page.is_visible("#view-settings"))
        r = page.evaluate(ROW, "#more-seg")
        check(f"{width}: its tabs are Settings, How it works, Updates, About", [x["t"] for x in r["bs"]] == ["Settings", "How it works", "Updates", "About"], [x["t"] for x in r["bs"]])
        check(f"{width}: no sideways scroll on Settings", r["page"])
        bar = page.evaluate("() => [...document.querySelectorAll('.arc [data-tab]')].map(b => [b.dataset.tab, b.textContent.trim(), !!b.querySelector('svg[data-icon]')])")
        check(f"{width}: the bar's fourth piece is Settings with an icon", bar[3] == ["settings", "Settings", True] and [x[1] for x in bar] == ["Nexus", "Models", "Painting", "Settings"], bar)
        page.click("#version-tag"); page.wait_for_timeout(300)
        check(f"{width}: tapping the version number still opens Updates", page.is_visible("#view-updates") and page.get_attribute('#more-seg [data-page="updates"]', "aria-selected") == "true")
        page.close()

    print("\n--- the start page, old links and saved pages ---")
    page = start(b, 390, "dark")
    circle = page.evaluate("() => ({ on: document.body.classList.contains('launching'), t: [...document.querySelectorAll('.arc [data-tab]')].map(b => b.textContent.trim()) })")
    check("the start page circle says Settings, not Tools", circle["on"] and circle["t"] == ["Nexus", "Models", "Painting", "Settings"], circle)
    page.close()

    for how, hash_, seed in (("#guides", "#guides", None), ("the old #compendium", "#compendium", None), ("a saved last page of guides", "", {"tab": "guides"}),
                             ("a saved last page of compendium", "", {"tab": "compendium"})):
        page = start(b, 390, "dark", hash_, seed)
        if seed:   # a saved last page opens the start page; tapping Painting then shows the Guides tab it was left on
            page.click('.arc [data-tab="recipes"]')
        page.wait_for_timeout(300)
        check(f"{how} lands on Painting, Guides", page.evaluate("() => settings.tab + '/' + settings.recipeView") == "recipes/guides" and page.is_visible("#guides-view"),
              page.evaluate("() => settings.tab + '/' + settings.recipeView"))
        page.close()

    print("\n--- guides open and go back, from anywhere ---")
    page = start(b, 390, "dark", "#units")
    page.evaluate("() => openGuide('painting-terms-glossary', 'guide')"); page.wait_for_timeout(400)
    check("a link to one guide opens Painting > Guides on that entry",
          page.evaluate("() => settings.tab + '/' + settings.recipeView + '/' + guidesState.view") == "recipes/guides/entry" and page.is_visible("#guides-view") and page.is_visible("#compendium-body h2, #compendium-body h3"))
    check("the bar lights Painting, not Settings", page.get_attribute('.tabs [data-tab="recipes"]', "aria-current") == "page" and page.get_attribute('.tabs [data-tab="settings"]', "aria-current") is None)
    page.click('#recipe-seg [data-view="colourlab"]'); page.wait_for_timeout(300)
    check("the Colour tab shows the colour wheel page", page.is_visible("#colourlab-view") and not page.is_visible("#guides-view"))
    page.click('#recipe-seg [data-view="palette"]'); page.wait_for_timeout(300)
    check("the Palette tab shows the paints", page.is_visible("#palette-view") and not page.is_visible("#guides-view"))
    page.click('#recipe-seg [data-view="guides"]'); page.wait_for_timeout(300)
    check("tapping the Guides tab itself opens the category list", page.evaluate("() => guidesState.view") == "home")
    page.click('#compendium-body input'); page.keyboard.type("glaze"); page.wait_for_timeout(500)
    check("searching Guides still lists matching entries", page.locator("#compendium-body button, #compendium-body a").count() > 3)
    page.close()

    print("\n--- Settings details and Help wording ---")
    page = start(b, 390, "dark", "#settings")
    page.click("#card-fold-appearance-themes-button"); page.wait_for_timeout(300)
    heads = page.evaluate("() => [...document.querySelectorAll('#appearance-themes-card h3')].map(h => h.textContent.trim())")
    check("Appearance and Themes has a Stage colours heading and no plain Colours heading", "Stage colours" in heads and "Colours" not in heads, heads)
    check("the Faction colours section is untouched", page.locator("#faction-colours-card h2, #faction-colours-card summary", has_text="Faction colours").count() >= 1)
    page.click('#more-seg [data-page="help"]'); page.wait_for_timeout(300)
    help_text = " ".join(page.evaluate("() => document.getElementById('view-help').textContent").split())   # text_content: Help folds are shut
    check("Help names Settings and the five Painting tabs, and no longer says Tools", "Painting has five: Recipes, Schemes, Colour, Palette and Guides" in help_text and "Tools" not in help_text.replace("Tools and prep", ""))
    check("Help says Stage colours and puts Guides in Painting", "Appearance and Themes → Stage colours" in help_text and "Guides (in Painting)" in help_text)
    page.close()
    b.close()

check("no page errors", not errors, errors[:3])
print("\n%d failed" % len(failed) if failed else "\nAll checks passed")
sys.exit(1 if failed else 0)
