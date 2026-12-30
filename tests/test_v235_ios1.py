"""IOS1 (v235): the iPhone install card says "install first": one wording with nothing of your own, another (with a full
backup button) once you have something. New behaviour only. Serve the repo first (run_all.py does), then:
python3 tests/test_v235_ios1.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright
from launch_helpers import leave_launch

BASE = "http://localhost:%s" % os.environ.get("SOG_PORT", "8765")
failed, errors = [], []
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"
ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36"
DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
OWN = [{"id": 11, "name": "Mine", "hobby": "", "faction": "", "stage": 1, "count": 3}]
EXAMPLE = [{"id": 1, "name": "Captain", "hobby": "Sci-fi", "faction": "Ash wardens", "stage": 3, "count": 1, "example": True}]

def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)))
    if not ok: failed.append(name)

def open_app(b, units, ua=IPHONE, width=390, mode="dark", standalone=False):
    ctx = b.new_context(viewport={"width": width, "height": 800}, user_agent=ua, reduced_motion="reduce", service_workers="block", accept_downloads=True)
    if standalone: ctx.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true })")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/manifest.json")
    page.evaluate("([u, m]) => { localStorage.clear(); localStorage.setItem('mini-tracker-models', u); localStorage.setItem('shades-of-grey-settings', JSON.stringify({ tab: 'dashboard', appearance: m })); }",
                  [json.dumps(units), mode])
    page.goto(BASE + "/index.html")
    page.wait_for_function("() => window.minifolioStarted === true")
    leave_launch(page)
    return ctx, page

with sync_playwright() as p:
    b = p.chromium.launch()
    for name, units in (("no units", []), ("only examples", EXAMPLE)):
        ctx, page = open_app(b, units)
        seen = page.inner_text("#iphone-warning")
        check(name + ": says install first, with the three dots and Open as Web App", "Install first, then add your models." in seen
              and "(on newer iPhones, the three dots first)" in seen and "Open as Web App" in seen and "Before installing" not in seen, seen)
        check(name + ": no backup button", not page.is_visible("#iphone-backup"))
        ctx.close()

    # Own data other than units. Each starts from the app's own examples, adds one thing and reloads.
    for name, js, want in (
            ("untouched examples", "0", False),
            ("recipe only", "book.recipes.push({ id: 900, name: 'My red', part: '', notes: '', steps: [] })", True),
            ("paint only", "book.paints.push({ id: 900, name: 'My paint', brand: '', colour: '#123456' })", True),
            ("wishlist only", "settings.modelWishes = [{ id: 1, name: 'Tank', count: 1 }]", True)):
        ctx, page = open_app(b, [])
        page.evaluate("() => { localStorage.clear(); }")
        page.reload()
        page.wait_for_function("() => window.minifolioStarted === true")
        leave_launch(page)
        examples = page.evaluate("() => models.every(m => m.example) && book.recipes.length > 0 && book.paints.length > 0")
        page.evaluate("() => { " + js + "; save(); saveSettings(); }")
        page.reload()
        page.wait_for_function("() => window.minifolioStarted === true")
        leave_launch(page)
        page.evaluate("showTab('dashboard')")
        check(f"{name}: card {'b, with the backup button' if want else 'a'}", examples and page.is_visible("#iphone-backup") == want
              and page.is_visible("#iphone-steps-own") == want and page.is_visible("#iphone-steps") != want, page.inner_text("#iphone-warning"))
        ctx.close()

    ctx, page = open_app(b, OWN)
    seen = page.inner_text("#iphone-warning")
    check("own units: says save a backup with photos first", "Before installing, save a backup with photos:" in seen and "restore the backup" in seen and "Install first" not in seen, seen)
    with page.expect_download() as got:
        page.click("#iphone-backup")
    data = json.load(open(got.value.path(), encoding="utf-8"))
    check("own units: the button makes the full backup", got.value.suggested_filename.startswith("minifolio-full-backup-") and "photoFiles" in data,
          got.value.suggested_filename)
    page.click("#iphone-warning-ok")
    check("Got it hides the card", not page.is_visible("#iphone-warning"))
    for days, hidden in ((29, True), (31, False)):
        page.evaluate("(n) => { const d = new Date(); d.setDate(d.getDate() - n); const s = JSON.parse(localStorage.getItem('shades-of-grey-settings')); s.iphoneWarningHidden = d.toLocaleDateString('en-CA'); localStorage.setItem('shades-of-grey-settings', JSON.stringify(s)); }", days)
        page.reload()
        page.wait_for_function("() => window.minifolioStarted === true")
        leave_launch(page)
        check(f"{days} days after Got it: card {'hidden' if hidden else 'back'}", page.is_visible("#iphone-warning") != hidden)
    ctx.close()

    for name, kw in (("opened from the Home Screen", {"standalone": True}), ("Android", {"ua": ANDROID}), ("desktop", {"ua": DESKTOP})):
        ctx, page = open_app(b, OWN, **kw)
        check(name + ": no card", not page.is_visible("#iphone-warning"))
        ctx.close()

    for width in (320, 390):
        for mode in ("dark", "light"):
            for units in ([], OWN):
                ctx, page = open_app(b, units, width=width, mode=mode)
                fit = page.evaluate("() => { const c = document.getElementById('iphone-warning'), r = c.getBoundingClientRect(); return { page: document.documentElement.scrollWidth <= innerWidth, card: c.scrollWidth <= c.clientWidth, buttons: [...c.querySelectorAll('button')].filter(x => x.offsetParent).every(x => { const q = x.getBoundingClientRect(); return q.height >= 43.5 && q.right <= r.right && x.scrollWidth <= x.clientWidth; }) }; }")
                check(f"{width} px {mode} {'own units' if units else 'no units'}: fits, 44 px buttons", all(fit.values()), fit)
                if os.environ.get("SOG_SHOTS"): page.screenshot(path=f"{os.environ['SOG_SHOTS']}/{width}-{mode}-{len(units)}.png")
                ctx.close()
    b.close()

check("no page errors", not errors, errors)
sys.exit(1 if failed else 0)
