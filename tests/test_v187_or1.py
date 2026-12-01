"""v187 tests (chunk OR1): the Mentor and the app icon use Classic's cyan, green and indigo.
New behaviour only. Run with `python3 tests/run_all.py`, or serve the repo folder and run this file on its own."""
import os, sys
from playwright.sync_api import sync_playwright
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v31 as t

results = []
def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  -> {str(detail)[:400]}"))

def rgb(h):
    return "rgb(%d, %d, %d)" % tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

CYAN, GREEN, INDIGO, STEEL, GREY = rgb("#5fe0ea"), rgb("#7ddc8a"), rgb("#9098ff"), rgb("#4968a0"), rgb("#8193ad")

# Draw each look on the page under a theme and mode, and read the colours of the parts that changed
PROBE = """([theme, mode]) => {
  const root = document.documentElement; root.dataset.t = theme; root.dataset.m = mode;
  const box = document.createElement('div'); document.body.appendChild(box);
  const get = (look, sel, prop) => { box.innerHTML = MENTOR_LOOKS[look].neutral; return getComputedStyle(box.querySelector(sel))[prop]; };
  const mix = document.createElement('i'); document.body.appendChild(mix);
  const old = (css) => { mix.style.color = css; return getComputedStyle(mix).color; };
  const out = { k0: get('futuristic', '.ml-k0', 'stroke'), k1: get('futuristic', '.ml-k1', 'stroke'), k2: get('futuristic', '.ml-k2', 'stroke'),
    k3: get('futuristic', '.ml-k3', 'stroke'), k4: get('futuristic', '.ml-k4', 'stroke'), eye: get('futuristic', '.ml-h-eye1', 'fill'),
    oldK2: old('color-mix(in srgb, var(--mentor-t2) 50%, var(--mentor-dot))'), dot: old('var(--mentor-dot)'),
    st4: get('magical', '.ml-m-st4', 'fill'), oldSt4: old('color-mix(in srgb, var(--mentor-dot) 60%, var(--mentor-t2))') };
  box.remove(); mix.remove(); return out; }"""

def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 390, "height": 844})
        page.goto(t.BASE)
        page.wait_for_function("() => typeof MENTOR_LOOKS !== 'undefined'")
        for mode in ("dark", "light"):
            r = page.evaluate(PROBE, ["classic", mode])
            check(f"Classic {mode}: the five ring segments are grey, indigo, steel blue, green and cyan; the eye is cyan",
                  [r["k0"], r["k1"], r["k2"], r["k3"], r["k4"], r["eye"]] == [GREY, INDIGO, STEEL, GREEN, CYAN, CYAN], r)
        r = page.evaluate(PROBE, ["classic", "dark"])
        check("Classic: Magical's bottom slab is the green", r["st4"] == GREEN, r)
        for theme in ("parchment", "forge", "bench"):
            r = page.evaluate(PROBE, [theme, "dark"])
            check(f"{theme}: the fourth segment, bottom segment and Magical's slab keep their old mixes",
                  r["k2"] == r["oldK2"] and r["k3"] == r["dot"] and r["st4"] == r["oldSt4"], r)
        b.close()
    for size in (192, 512):
        im = Image.open(os.path.join(t.ROOT, f"icon-{size}.png")).convert("RGB")
        px = {c for _, c in im.getcolors(maxcolors=100000) if True}
        have = {c: sum(n for n, cc in im.getcolors(maxcolors=100000) if cc == c) for c in [(0x5f, 0xe0, 0xea), (0x7d, 0xdc, 0x8a), (0x90, 0x98, 0xff), (0x49, 0x68, 0xa0)]}
        check(f"icon-{size}.png: draws the cyan, green, indigo and steel blue", all(n > size * 2 for n in have.values()), have)
        old = {(0x5e, 0xea, 0xd4), (0xc4, 0xb5, 0xfd), (0xa1, 0xc4, 0xfd), (0x7d, 0xd3, 0xfc)}
        check(f"icon-{size}.png: no old mint, violet, periwinkle or ice blue left", not (px & old), sorted(px & old)[:5])
        check(f"icon-{size}.png: same size and same dark corner", im.size == (size, size) and im.getpixel((2, 2)) == (11, 18, 32), im.size)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

main()
