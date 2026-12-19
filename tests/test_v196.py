"""MF1 tests for Minifolio: Mentor's "Tell us" and "Not what I asked?" links (new behaviour only).
1. Where the links show: "Tell us" under an "I do not know" line and above its chips; "Not what I asked?" last under a guide answer, a colour answer, a
   "Did you mean" chip and "Did you mean" choices; neither under a thank-you.
2. What the link carries: exactly the app version, the question (cut at 200 characters) and the key of the first entry (or "none"); special characters survive.
3. Nothing is stored or sent before a tap; a tap opens the form once in a new tab; both links hide while offline and come back online.
4. The window at 320, 360 and 390 px wide, dark and light: the links are 44 px or more, overlap nothing, no sideways scroll.
Run all tests with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys, json, re
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v24 as t

results = []

def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {detail}"))

def open_it(page):
    page.click("#mentor-button")
    page.wait_for_selector(".mentor-window")
    page.wait_for_function("() => document.querySelector('.mentor-window').getAnimations().every(a => a.playState === 'finished')")

def ask(page, text):
    page.fill(".mentor-input", text)
    page.keyboard.press("Enter")
    page.locator(".mentor-reply").last.wait_for()
    return page.locator(".mentor-reply").nth(page.locator(".mentor-reply").count() - 1)   # fixed to this reply, not "the last one"

# the reply's children in order: "lead", "tell" (Tell us), "quiet" (Not what I asked?), "chips", "other"
KIDS = """(box) => [...box.children].map(c => c.classList.contains('mentor-lead') ? 'lead' : c.classList.contains('mentor-tell') ? (c.textContent === 'Tell us' ? 'tell' : 'quiet')
    : c.classList.contains('mentor-chips') ? 'chips' : 'other')"""

def kids(box):
    return box.evaluate(KIDS)

def tell_params(box):
    href = box.locator(".mentor-tell").get_attribute("href")
    u = urlparse(href)
    return u, parse_qs(u.query, keep_blank_values=True)

def main():
    errors, outside = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 360, "height": 640}, service_workers="block", reduced_motion="reduce", color_scheme="dark")
        ctx.route("https://tally.so/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<p>form</p>"))
        page = ctx.new_page()
        page.on("pageerror", lambda x: errors.append(str(x)))
        ctx.on("request", lambda r: outside.append(r.url) if not r.url.startswith(("http://localhost", "data:", "blob:")) else None)
        t.fresh(page)
        shown = page.inner_text("#version-tag").strip()
        open_it(page)

        print("\n--- 1. Where the links show ---")
        beer = ask(page, "can I thin paint with beer")
        k = kids(beer)
        check("'I do not know': Tell us sits after the line and before the starter chips", k[:3] == ["lead", "tell", "chips"] and beer.locator(".mentor-chips .mentor-chip").count() >= 1, k)
        check("'I do not know' has one link and not the other one", k.count("tell") == 1 and "quiet" not in k, k)
        unknown = ask(page, "what is the weather in paris")
        check("an 'I do not know' with no chips still has Tell us", kids(unknown) == ["lead", "tell"], kids(unknown))
        guide = ask(page, "How can I make orange glow")
        k = kids(guide)
        check("a guide answer ends with Not what I asked?, after its sources", k[-1] == "quiet" and k.count("quiet") == 1 and "tell" not in k and guide.locator(".mentor-source").count() >= 1, k)
        colour = ask(page, "what goes with orange")
        check("a colour answer ends with Not what I asked?", kids(colour)[-1] == "quiet" and "tell" not in kids(colour), kids(colour))
        maybe = ask(page, "metal")
        check("a 'Did you mean' chip answer ends with Not what I asked?", maybe.locator(".mentor-dym").count() == 1 and kids(maybe)[-1] == "quiet", kids(maybe))
        choices = ask(page, "painting a tank")
        k = kids(choices)
        check("'Did you mean' choices end with Not what I asked? after the chips", choices.locator(".mentor-dym-choices").count() == 1 and k[-1] == "quiet" and k[-2] == "chips", k)
        thanks = ask(page, "thanks")
        check("a thank-you gets no link", thanks.locator(".mentor-tell").count() == 0)
        check("the link text is plain (no sentence, no em dash)", all(x in ("Tell us", "Not what I asked?") for x in page.locator(".mentor-tell").all_inner_texts()))

        print("\n--- 2. What the link carries ---")
        u, q = tell_params(unknown)
        check("it is the Tally form, opening in a new tab", u.netloc == "tally.so" and u.path == "/r/Y5Lka6" and unknown.locator(".mentor-tell").get_attribute("target") == "_blank"
              and "noopener" in unknown.locator(".mentor-tell").get_attribute("rel"), unknown.locator(".mentor-tell").get_attribute("href"))
        check("exactly three values: version, mentor_question, mentor_entry", sorted(q) == ["mentor_entry", "mentor_question", "version"], q)
        check("a question Mentor could not answer: question as typed, entry 'none', the version people read",
              q["mentor_question"] == ["what is the weather in paris"] and q["mentor_entry"] == ["none"] and q["version"] == [shown], q)
        typo = ask(page, "how can I make orange glwo")
        _, q = tell_params(typo)
        check("a typo question is sent as typed, with the first entry's key", q["mentor_question"] == ["how can I make orange glwo"] and q["mentor_entry"] == ["fiery-red-glow"], q)
        long_q = ("how do I paint a dragon " * 11).strip()
        longer = ask(page, long_q)
        _, q = tell_params(longer)
        check("a question over 200 characters is cut to 200", len(long_q) > 200 and q["mentor_question"] == [long_q[:200]] and len(q["mentor_question"][0]) == 200, [len(long_q), q["mentor_question"]])
        odd = ask(page, "painting wood & rust #1 100% café")
        _, q = tell_params(odd)
        check("characters such as & # % and an accent arrive whole", q["mentor_question"] == ["painting wood & rust #1 100% café"] and sorted(q) == ["mentor_entry", "mentor_question", "version"], q)
        _, q = tell_params(choices)
        check("a 'Did you mean' choices answer names the first choice's entry", q["mentor_entry"] == ["painting-vehicles-by-brush"], q)

        print("\n--- 3. Nothing stored or sent before a tap; offline ---")
        stored = page.evaluate("() => JSON.stringify([localStorage, sessionStorage].map(s => Object.keys(s).map(k => s.getItem(k))))")
        check("none of the questions are in local or session storage", all(w not in stored for w in ["weather in paris", "glwo", "painting wood", "dragon"]))
        check("no request left the app for any other website before a tap", not outside, outside)
        with ctx.expect_page() as opened:
            unknown.locator(".mentor-tell").click()
        tab = opened.value
        tab.wait_for_load_state()
        sent = [x for x in outside if "tally.so" in x]
        check("a tap opens the form once, in a new tab, with the question in it", len(sent) == 1 and "mentor_question=what%20is%20the%20weather%20in%20paris" in sent[0] and "mentor_entry=none" in sent[0], outside)
        tab.close()
        check("the app page still holds nothing about the question", "weather in paris" not in page.evaluate("() => JSON.stringify(Object.keys(localStorage).map(k => localStorage.getItem(k)))"))
        ctx.set_offline(True)
        page.wait_for_function("() => navigator.onLine === false")
        page.wait_for_function("() => [...document.querySelectorAll('.mentor-tell')].every(a => a.hidden)")
        check("offline: every link is hidden", page.locator(".mentor-tell:visible").count() == 0 and page.locator(".mentor-tell").count() >= 6)
        off = ask(page, "what is the weather in rome")
        check("offline: a new answer has its link hidden too", off.locator(".mentor-tell").count() == 1 and not off.locator(".mentor-tell").is_visible())
        ctx.set_offline(False)
        page.wait_for_function("() => [...document.querySelectorAll('.mentor-tell')].every(a => !a.hidden)")
        check("back online: the links show again", page.locator(".mentor-tell:visible").count() >= 6)

        print("\n--- 4. The window at 320, 360 and 390 wide, dark and light ---")
        LAY = """() => { const out = [];
            for (const box of document.querySelectorAll('.mentor-reply')) { const a = box.querySelector('.mentor-tell'); if (!a) continue;
              const r = a.getBoundingClientRect();
              const others = [...box.querySelectorAll('button, a, .mentor-lead, .mentor-more')].filter(x => x !== a).map(x => x.getBoundingClientRect());
              const hit = others.some(o => o.width && o.height && r.left < o.right - 0.5 && r.right > o.left + 0.5 && r.top < o.bottom - 0.5 && r.bottom > o.top + 0.5);
              out.push({ w: Math.round(r.width), h: Math.round(r.height), hit, cut: r.right > innerWidth + 0.5 || r.left < -0.5 }); }
            return { n: out.length, small: out.filter(o => o.w < 44 || o.h < 44).length, hit: out.filter(o => o.hit).length, cut: out.filter(o => o.cut).length,
                     sideways: document.documentElement.scrollWidth > innerWidth }; }"""
        for width in (320, 360, 390):
            for scheme in ("dark", "light"):
                page.set_viewport_size({"width": width, "height": 640})
                page.emulate_media(color_scheme=scheme)
                lay = page.evaluate(LAY)
                check(f"{width} px {scheme}: links 44 px or more, overlapping nothing, no sideways scroll",
                      lay["n"] >= 6 and lay["small"] == 0 and lay["hit"] == 0 and lay["cut"] == 0 and not lay["sideways"], lay)
        print("\n--- 5. The wording: privacy page, Help > Privacy, Help > Mentor ---")
        priv_page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "privacy.html"), encoding="utf-8").read()
        LINE = "If you tap Tell us or Not what I asked? in Mentor, the form includes the question you typed, which answer Mentor showed, and the app version. It is only sent if you submit the form."
        check("the privacy page has the added line, after the Feedback (Tally) item", LINE in priv_page and priv_page.index("<strong>Feedback (Tally).</strong>") < priv_page.index(LINE) < priv_page.index("<strong>Hosting (Cloudflare).</strong>"))
        check("the privacy page date is a real date after 9 December 2026 (v211 moved it on), with no em dash", re.search(r"Last updated: \d{1,2} December 2026", priv_page) and not re.search(r"Last updated: 9 December 2026", priv_page) and "\u2014" not in priv_page)
        page.set_viewport_size({"width": 360, "height": 640})
        text = page.evaluate("() => [document.getElementById('privacy-mentor').textContent, document.getElementById('help-mentor').textContent]")
        pm, hm = [" ".join(x.split()) for x in text]
        check("Help > Privacy: not stored, and not sent unless Tell us or Not what I asked? is tapped and the form submitted",
              "not stored" in pm and "It is not sent anywhere unless you tap Tell us or Not what I asked?" in pm and "only sent if you submit the form" in pm and "is not sent anywhere and" not in pm, pm)
        check("Help > Mentor has the one added sentence", "If Mentor gets it wrong, tap Not what I asked? under the answer (or Tell us when it does not know) to send us the question." in hm, hm)
        check("no em dash in the new Help wording", "\u2014" not in pm and "\u2014" not in hm)
        check("no page errors", not errors, errors)
        browser.close()

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

main()
