// PE1b: the photo editor, part 1b. A full-screen layer where you paint over the background of a photo to black it out.
// PE1c: a second effect, Blur. One effect per photo; switching it redraws the whole painted area from the same mask.
//
// How it is built (on purpose, because later parts add to it):
//   - The picture is never changed while you paint. What you paint goes into a MASK: a plain list with one number per pixel
//     (0 = not painted, 255 = fully painted), no canvas inside it. The screen shows the picture with the effect applied
//     through the mask. The rubber simply takes paint off the mask, which puts the original picture back.
//     (Tap-select, reopening the editor later and more effects add to this same mask.)
//   - PE2: the Select tool. A tap adds the connected area of similar colour to that same mask. It works on a smaller copy of the
//     picture (500 px across at most) kept as CIELAB colours, fills outwards from the tap with its own stack (no recursion), and
//     scales the result back up with a 1 to 2 px soft edge. The Range slider redoes the last tap live.
//   - Only ONE editor can be open at a time, and everything it holds (picture, mask, undo steps, the canvas) is let go when it closes.
//   - Undo keeps, for each stroke, only the rectangle of the mask that stroke touched, as it was just before the stroke.
//
// The app calls PhotoEditor.open({ blob, index, count, onState }) and waits for the answer:
//   { status: "edited", blob }   painted something, Done pressed: blob is the new picture (JPEG)
//   { status: "unchanged" }      Done pressed with nothing painted
//   { status: "skip" }           Skip, the X, Escape or the phone's Back arrow
(function () {
  "use strict";

  const MAX_SIDE = 1200;                  // the size the app stores a photo at
  const UNDO_CAP_BYTES = 20 * 1024 * 1024; // about 20 MB of undo steps; the oldest go first
  const UNDO_MIN_STEPS = 10;              // but at least this many steps are always kept (10 full-picture steps are at most 14.4 MB)
  const GROW_MARGIN = 48;                 // a stroke's saved rectangle grows in jumps of about this much, so it is rarely copied again
  // PE5: zoom. 1 is the whole picture ("Fit"). The picture can be pulled so its edge sits this far inside the screen, never further.
  const ZOOM_MAX = 8;
  const ZOOM_STEP = 2;                    // what Zoom in and Zoom out multiply by
  const PAN_KEEP_PX = 48;
  const PAN_KEY_PX = 48;                  // one arrow key press moves the picture this far
  const JPEG_QUALITY = 0.82;              // the same as the app's own full-size pictures
  // Brush sizes are how wide the brush looks ON THE SCREEN (in CSS pixels), so small feels the same on any picture.
  const BRUSH_SCREEN_PX = { small: 12, medium: 28, large: 56 };
  // Select (PE2). The fill runs on a copy at most this many pixels across, so a tap is quick on a slow phone.
  const SELECT_MAX_SIDE = 500;
  const RANGE_DEFAULT = 50;                // the Range slider runs 0 (narrow) to 100 (wide); the middle is the default
  const EDGE_SOFT_PX = 1.5;                // the selected edge fades over about this many picture pixels
  // How far a colour may be from the tapped colour (CIELAB distance, about 1 = barely visible, 20 = clearly another colour).
  // A bigger Range is always a bigger number, so a wider Range never selects less.
  const rangeToTolerance = (range) => 4 + 0.3 * range;   // 4 (narrow) to 34 (wide), 19 in the middle
  const SEED_RADIUS = 2;                   // the tapped colour is the average of a 5 x 5 patch (on the small copy)

  // sRGB to CIELAB (D65), for a whole picture. Returns a Float32Array with L, a, b for every pixel.
  const LINEAR = new Float32Array(256);
  for (let i = 0; i < 256; i++) { const c = i / 255; LINEAR[i] = c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }
  // f(t) of the Lab formula from a table of 4096 steps (a cube root per channel per pixel is the slow part on a phone); the error is under 0.05.
  const F_STEPS = 4096, F_TABLE = new Float32Array(F_STEPS + 1);
  for (let i = 0; i <= F_STEPS; i++) { const t = i / F_STEPS; F_TABLE[i] = t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116; }
  function toLab(px, count) {
    const lab = new Float32Array(count * 3);
    const f = (t) => F_TABLE[(t * F_STEPS + 0.5) | 0];
    for (let i = 0, p = 0, o = 0; i < count; i++, p += 4, o += 3) {
      const r = LINEAR[px[p]], g = LINEAR[px[p + 1]], b = LINEAR[px[p + 2]];
      const fx = f((0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047);
      const fy = f(0.2126729 * r + 0.7151522 * g + 0.0721750 * b);
      const fz = f((0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883);
      lab[o] = 116 * fy - 16; lab[o + 1] = 500 * (fx - fy); lab[o + 2] = 200 * (fy - fz);
    }
    return lab;
  }

  // The connected area around (sx, sy) whose colour is within tol of ref. Own stack, four-way neighbours, nothing recursive.
  // Returns { sel, x0, y0, x1, y1 }: sel has 1 for selected pixels (0 elsewhere); the box (far edge not included) holds all of them.
  function fillSimilar(lab, sw, sh, sx, sy, ref, tol) {
    const n = sw * sh, tol2 = tol * tol;
    const sel = new Uint8Array(n);                // 0 not looked at yet, 1 selected, 2 looked at and too different
    const stack = new Int32Array(n);              // every pixel is pushed at most once, so n places are always enough
    let sp = 0;
    const seed = sy * sw + sx;
    sel[seed] = 1; stack[sp++] = seed;            // the tapped pixel is always in
    const rl = ref[0], ra = ref[1], rb = ref[2];
    let x0 = sx, x1 = sx, y0 = sy, y1 = sy;
    while (sp > 0) {
      const i = stack[--sp];
      const x = i % sw, y = (i - x) / sw;
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
      for (let k = 0; k < 4; k++) {
        let j;
        if (k === 0) { if (x === 0) continue; j = i - 1; }
        else if (k === 1) { if (x === sw - 1) continue; j = i + 1; }
        else if (k === 2) { if (y === 0) continue; j = i - sw; }
        else { if (y === sh - 1) continue; j = i + sw; }
        if (sel[j] !== 0) continue;
        const o = j * 3, dl = lab[o] - rl, da = lab[o + 1] - ra, db = lab[o + 2] - rb;
        if (dl * dl + da * da + db * db <= tol2) { sel[j] = 1; stack[sp++] = j; } else sel[j] = 2;
      }
    }
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (sel[y * sw + x] === 2) sel[y * sw + x] = 0;   // only 0 and 1 from here on
    return { sel, x0, y0, x1: x1 + 1, y1: y1 + 1 };
  }

  // The effects. Each says how one pixel looks when m (0 to 255) of it is painted.
  // pixel(base, p, m, out, q, extra): base[p..p+3] is the original pixel, out[q..q+3] is where the result goes.
  // prepare(ed) (optional) makes whatever picture the effect needs, once per photo, and is handed to pixel() as extra.
  const BLUR_SHRINK_STEPS = 4;   // the picture is halved this many times: 1/16 of its size (a 1200 px picture becomes 75 px wide)
  const EFFECTS = {
    blackout: {
      label: "Black out",
      pixel(base, p, m, out, q) {
        const keep = 255 - m;   // how much of the original is left
        out[q] = (base[p] * keep / 255) | 0;
        out[q + 1] = (base[p + 1] * keep / 255) | 0;
        out[q + 2] = (base[p + 2] * keep / 255) | 0;
        out[q + 3] = base[p + 3];
      },
    },
    blur: {
      label: "Blur",
      prepare(ed) { if (!ed.blur) ed.blur = makeBlurred(ed.img, ed.w, ed.h); return ed.blur; },
      pixel(base, p, m, out, q, blurred) {
        const keep = 255 - m;   // painted pixels slide from the original to the blurred picture, so the edge of the brush stays soft
        out[q] = (base[p] * keep + blurred[p] * m) / 255 | 0;
        out[q + 1] = (base[p + 1] * keep + blurred[p + 1] * m) / 255 | 0;
        out[q + 2] = (base[p + 2] * keep + blurred[p + 2] * m) / 255 | 0;
        out[q + 3] = base[p + 3];
      },
    },
    colour: {
      label: "Colour",
      prepare(ed) { return ed.colour; },   // [r, g, b] of the chosen block colour
      pixel(base, p, m, out, q, c) {
        const keep = 255 - m;   // painted pixels slide from the original to the plain colour, so the edge of the brush stays soft
        out[q] = (base[p] * keep + c[0] * m) / 255 | 0;
        out[q + 1] = (base[p + 1] * keep + c[1] * m) / 255 | 0;
        out[q + 2] = (base[p + 2] * keep + c[2] * m) / 255 | 0;
        out[q + 3] = base[p + 3];
      },
    },
  };

  // PE4: the swatches. Fixed ones first, then the theme's own colours (read when the editor opens), then Custom.
  const FIXED_SWATCHES = [["White", "#ffffff"], ["Light grey", "#cfd4da"], ["Mid grey", "#808790"], ["Dark slate", "#2a3540"], ["Cold blue", "#3b6ea5"]];
  let lastLook = null;   // the effect and colour of the photo before, so photos in one pick share a look. Never saved.
  function hexToRgb(hex) { const n = parseInt(hex.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function cssColourToHex(value) {   // any CSS colour the theme gives, as #rrggbb (through a 1 px canvas)
    try {
      const c = document.createElement("canvas"); c.width = c.height = 1;
      const x = c.getContext("2d"); x.fillStyle = "#000"; x.fillStyle = value; x.fillRect(0, 0, 1, 1);
      const d = x.getImageData(0, 0, 1, 1).data;
      return "#" + [d[0], d[1], d[2]].map(v => v.toString(16).padStart(2, "0")).join("");
    } catch (e) { return "#000000"; }
  }

  // The blurred copy of a whole picture, as plain pixel data (w x h x 4), made with drawImage only. It does NOT use the canvas "filter"
  // setting, which older iPhone Safari lacks. The picture is shrunk by halves (each half-size copy averages 2 x 2 pixels, so fine detail
  // is really averaged away and not just skipped) down to 1/16 size, then drawn back up by doubling with smoothing on. It is made from
  // the whole original picture and not from what is painted, so painted edges do not pick up black. The canvases used are let go at once.
  function makeBlurred(img, w, h) {
    const canvases = [];
    const newCanvas = (cw, ch) => {
      const c = document.createElement("canvas");
      c.width = cw; c.height = ch;
      const x = c.getContext("2d");
      x.imageSmoothingEnabled = true;
      canvases.push(c);
      return { c, x };
    };
    try {
      const first = newCanvas(w, h);
      first.x.drawImage(img, 0, 0, w, h);
      const sizes = [[w, h]];
      const steps = [first.c];
      for (let i = 0; i < BLUR_SHRINK_STEPS; i++) {
        const [pw, ph] = sizes[sizes.length - 1];
        const nw = Math.max(1, Math.ceil(pw / 2)), nh = Math.max(1, Math.ceil(ph / 2));
        if (nw === pw && nh === ph) break;
        const next = newCanvas(nw, nh);
        next.x.drawImage(steps[steps.length - 1], 0, 0, nw, nh);
        sizes.push([nw, nh]);
        steps.push(next.c);
      }
      let from = steps[steps.length - 1];
      for (let i = sizes.length - 2; i >= 0; i--) {   // back up, one doubling at a time, to the full size
        const up = newCanvas(sizes[i][0], sizes[i][1]);
        up.x.drawImage(from, 0, 0, sizes[i][0], sizes[i][1]);
        from = up.c;
      }
      return from.getContext("2d").getImageData(0, 0, w, h).data;
    } finally {
      for (const c of canvases) { c.width = 0; c.height = 0; }
    }
  }

  let current = null;   // the one open editor, or null
  function countPainted(mask) { let n = 0; for (let i = 0; i < mask.length; i++) if (mask[i] > 127) n++; return n; }   // only for the tests

  function loadBlob(blob) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(blob);
      const img = new Image();
      img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("Unreadable image")); };
      img.src = url;
    });
  }

  function el(tag, className, text) {
    const e = document.createElement(tag);
    if (className) e.className = className;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function open(options) {
    const opts = options || {};
    if (current) return Promise.reject(new Error("The photo editor is already open"));
    return loadBlob(opts.blob).then((img) => new Promise((resolve) => {
      if (current) { resolve({ status: "skip" }); return; }

      // ----- the picture and the mask -----
      const scale = Math.min(1, MAX_SIDE / Math.max(img.width, img.height));
      const w = Math.max(1, Math.round(img.width * scale));
      const h = Math.max(1, Math.round(img.height * scale));
      const canvas = document.createElement("canvas");
      canvas.width = w; canvas.height = h;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      ctx.drawImage(img, 0, 0, w, h);
      const base = ctx.getImageData(0, 0, w, h).data;   // the untouched picture
      const mask = new Uint8Array(w * h);               // what has been painted

      const ed = {
        w, h, canvas, ctx, base, mask, img,
        blur: null,             // the blurred copy of the whole picture, made the first time Blur is used
        effect: "blackout",
        colour: null,           // PE4: [r, g, b] for the Colour effect, null until a swatch is picked
        swatch: null,           // PE4: which swatch is selected (its key)
        tool: "brush",          // "brush", "select" or "rubber"
        range: RANGE_DEFAULT,   // Select: 0 narrow to 100 wide
        small: null,            // Select: the small copy { sw, sh, lab }, made the first time it is needed
        lastTap: null,          // Select: the last tap { sx, sy, before, rect, stepped }, while the Range slider may still redo it
        tapMs: 0, labMs: 0, selectRuns: 0,   // only for the tests: how long the last tap and the small copy took
        size: "medium",
        view: { z: 1, px: 0, py: 0 },   // PE5: zoom and the picture's shift on the screen (CSS pixels). Not saved, not part of Undo.
        undo: [],               // saved rectangles of the mask, oldest first
        undoBytes: 0,
        stroke: null,           // the stroke being drawn: { pointerId, snap, last }
        pendingTap: null,       // PE5: the Select tap made by a finger that is still down { tap, pointerId }
        busy: false,
        closed: false,
      };
      current = ed;
      // Photos after the first in one pick start with the look of the one before. A single photo (index 0) starts fresh.
      if (opts.index > 0 && lastLook) { ed.effect = lastLook.effect; ed.colour = lastLook.colour; ed.swatch = lastLook.swatch; }

      // ----- the screen -----
      const root = el("div", "pe");
      root.setAttribute("role", "dialog");
      root.setAttribute("aria-modal", "true");
      root.setAttribute("aria-label", "Edit photo");

      const top = el("div", "pe-top");
      const title = el("span", "pe-title", opts.count > 1 ? `${opts.index + 1} of ${opts.count}` : "");
      const closeBtn = el("button", "pe-close", "✕");
      closeBtn.type = "button";
      closeBtn.setAttribute("aria-label", "Close and keep the photo as it is");
      closeBtn.title = "Close and keep the photo as it is";
      // PE5: zoom buttons sit in the top bar, beside the close button (the bottom controls are already full on a phone).
      const zoomGroup = el("div", "pe-zoom");
      zoomGroup.setAttribute("role", "group");
      zoomGroup.setAttribute("aria-label", "Zoom");
      const makeZoomBtn = (text, name, tip) => { const b = el("button", "pe-zoom-btn", text); b.type = "button"; b.setAttribute("aria-label", name); b.title = tip || name; return b; };
      const zoomOutBtn = makeZoomBtn("\u2212", "Zoom out");
      const zoomInBtn = makeZoomBtn("+", "Zoom in");
      const fitBtn = makeZoomBtn("Fit", "Fit", "Fit the whole picture");
      fitBtn.style.fontSize = "0.9375rem";
      zoomGroup.append(zoomOutBtn, zoomInBtn, fitBtn);
      top.append(title, zoomGroup, closeBtn);

      const stage = el("div", "pe-stage");
      canvas.className = "pe-canvas";
      stage.appendChild(canvas);

      const controls = el("div", "pe-controls");
      const makeChip = (label, group, value) => {
        const b = el("button", "chip", label);
        b.type = "button";
        b.dataset.group = group;
        b.dataset.value = value;
        return b;
      };
      const effectRow = el("div", "pe-row");
      effectRow.setAttribute("role", "group");
      effectRow.setAttribute("aria-label", "Effect");
      const effectChips = Object.keys(EFFECTS).map((v) => makeChip(EFFECTS[v].label, "effect", v));
      effectRow.append(...effectChips);
      // PE4: one row of swatches, shown only while Colour is the effect.
      const rootStyle = getComputedStyle(document.documentElement);
      const swatchList = FIXED_SWATCHES.map(([name, hex]) => ({ key: name, name, hex })).concat([
        { key: "theme-bg", name: "Theme background", hex: cssColourToHex(rootStyle.getPropertyValue("--background").trim() || "#0c1418") },
        { key: "theme-accent", name: "Theme accent", hex: cssColourToHex(rootStyle.getPropertyValue("--accent").trim() || "#7dd3fc") },
      ]);
      const swatchRow = el("div", "pe-row pe-swatches");
      swatchRow.setAttribute("role", "group");
      swatchRow.setAttribute("aria-label", "Colour");
      swatchRow.hidden = true;
      const swatchBtns = swatchList.map((sw) => {
        const b = el("button", "pe-swatch");
        b.type = "button";
        b.dataset.key = sw.key; b.dataset.hex = sw.hex;
        b.style.setProperty("--sw", sw.hex);
        b.setAttribute("aria-label", sw.name);
        b.title = sw.name;
        return b;
      });
      // Custom: a label holding the phone's own colour picker. The input sits on top and takes the tap.
      const customWrap = el("label", "pe-swatch pe-swatch-custom");
      customWrap.title = "Custom colour";
      const customInput = el("input", "pe-custom-input");
      customInput.type = "color";
      customInput.value = "#7a5cff";
      customInput.setAttribute("aria-label", "Custom colour");
      customWrap.appendChild(customInput);
      swatchRow.append(...swatchBtns, customWrap);
      const sizeRow = el("div", "pe-row");
      sizeRow.setAttribute("role", "group");
      sizeRow.setAttribute("aria-label", "Brush size");
      const sizeLabel = el("span", "pe-label", "Brush size");
      const sizeChips = [["Small", "small"], ["Medium", "medium"], ["Large", "large"]].map(([t, v]) => makeChip(t, "size", v));
      sizeRow.append(sizeLabel, ...sizeChips);
      const toolRow = el("div", "pe-row");
      toolRow.setAttribute("role", "group");
      toolRow.setAttribute("aria-label", "Tool");
      const toolChips = [["Brush", "brush"], ["Select", "select"], ["Rubber", "rubber"]].map(([t, v]) => makeChip(t, "tool", v));
      toolRow.append(...toolChips);
      // The Range slider takes the place of the brush sizes while Select is the tool.
      const rangeRow = el("div", "pe-row pe-range-row");
      rangeRow.hidden = true;
      const rangeLabel = el("span", "pe-label", "Range");
      const rangeInput = el("input", "pe-range");
      rangeInput.type = "range"; rangeInput.min = "0"; rangeInput.max = "100"; rangeInput.step = "1"; rangeInput.value = String(RANGE_DEFAULT);
      rangeInput.setAttribute("aria-label", "Range, narrow to wide");
      rangeRow.append(rangeLabel, rangeInput);

      const buttonRow = el("div", "pe-row pe-buttons");
      const makeButton = (label, cls) => { const b = el("button", cls, label); b.type = "button"; return b; };
      const undoBtn = makeButton("Undo", "plain-button");
      const resetBtn = makeButton("Reset", "plain-button");
      const skipBtn = makeButton("Skip", "plain-button");
      const doneBtn = makeButton("Done", "primary-button");
      buttonRow.append(undoBtn, resetBtn, skipBtn, doneBtn);

      controls.append(effectRow, swatchRow, sizeRow, rangeRow, toolRow, buttonRow);
      root.append(top, stage, controls);
      document.body.appendChild(root);
      const previousBodyOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      const focusBefore = document.activeElement;

      // ----- showing the picture through the mask -----
      // Redraw just one rectangle of the screen picture (x0,y0 to x1,y1, the far edge not included).
      function render(x0, y0, x1, y1) {
        x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(w, x1); y1 = Math.min(h, y1);
        const rw = x1 - x0, rh = y1 - y0;
        if (rw <= 0 || rh <= 0) return;
        const patch = ctx.createImageData(rw, rh);
        const out = patch.data;
        const effect = EFFECTS[ed.effect];
        const extra = effect.prepare ? effect.prepare(ed) : null;
        for (let y = 0; y < rh; y++) {
          let i = (y0 + y) * w + x0;
          let q = y * rw * 4;
          for (let x = 0; x < rw; x++, i++, q += 4) {
            const m = mask[i], p = i * 4;
            if (m === 0) { out[q] = base[p]; out[q + 1] = base[p + 1]; out[q + 2] = base[p + 2]; out[q + 3] = base[p + 3]; }
            else effect.pixel(base, p, m, out, q, extra);
          }
        }
        ctx.putImageData(patch, x0, y0);
      }

      // Make the picture as big as the screen allows, keeping its shape. (This is the size at Fit; zoom scales it with a transform.)
      let fitW = 0, fitH = 0;
      function fit() {
        const box = stage.getBoundingClientRect();
        const fitScale = Math.min(box.width / w, box.height / h);
        if (!(fitScale > 0)) return;
        fitW = Math.max(1, Math.floor(w * fitScale)); fitH = Math.max(1, Math.floor(h * fitScale));
        canvas.style.width = fitW + "px";
        canvas.style.height = fitH + "px";
        applyView();
      }

      // ----- zoom and move (PE5) -----
      // The picture is the canvas at its Fit size, centred in the stage, then moved by (px, py) and scaled by z around its own centre
      // (a CSS transform, so nothing is redrawn). A point u pixels from the picture's centre (at Fit size) is on the screen at
      // stageCentre + (px, py) + z * u. Pointer positions are turned back into picture pixels from the canvas's real on-screen box,
      // which already includes the transform, so painting and taps stay exact at any zoom.
      function stageCentre() { const b = stage.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, w: b.width, h: b.height }; }
      function clampView(v) {
        v.z = Math.max(1, Math.min(ZOOM_MAX, v.z || 1));
        if (v.z < 1.001) { v.z = 1; v.px = 0; v.py = 0; return v; }
        const c = stageCentre();
        // Some of the picture always stays on screen: its edge can come in from the screen edge by PAN_KEEP_PX at most.
        const limX = Math.max(0, (fitW * v.z - c.w) / 2 + PAN_KEEP_PX), limY = Math.max(0, (fitH * v.z - c.h) / 2 + PAN_KEEP_PX);
        v.px = Math.max(-limX, Math.min(limX, v.px || 0));
        v.py = Math.max(-limY, Math.min(limY, v.py || 0));
        return v;
      }
      function applyView() {
        const v = clampView(ed.view);
        canvas.style.transform = v.z === 1 ? "" : `translate(${v.px}px, ${v.py}px) scale(${v.z})`;
        canvas.classList.toggle("is-zoomed", v.z > 1 && fitW * v.z > w);
      }
      function setView(z, px, py) { ed.view.z = z; ed.view.px = px; ed.view.py = py; applyView(); }
      // Change the zoom and keep the picture point under the screen position (fx, fy) where it is.
      function zoomAbout(newZ, fx, fy) {
        const c = stageCentre(), v = ed.view;
        newZ = Math.max(1, Math.min(ZOOM_MAX, newZ));
        const k = newZ / v.z;
        setView(newZ, (fx - c.x) - k * ((fx - c.x) - v.px), (fy - c.y) - k * ((fy - c.y) - v.py));
      }
      function zoomButton(factor) { const c = stageCentre(); zoomAbout(ed.view.z * factor, c.x, c.y); }
      zoomInBtn.addEventListener("click", () => zoomButton(ZOOM_STEP));
      zoomOutBtn.addEventListener("click", () => zoomButton(1 / ZOOM_STEP));
      fitBtn.addEventListener("click", () => setView(1, 0, 0));
      // Mouse wheel (and a laptop's two-finger pinch, which arrives as a wheel with Ctrl held) zooms around the pointer.
      stage.addEventListener("wheel", (event) => {
        event.preventDefault();
        if (ed.busy) return;
        const lines = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 400 : 1;
        zoomAbout(ed.view.z * Math.exp(-event.deltaY * lines * (event.ctrlKey ? 0.01 : 0.002)), event.clientX, event.clientY);
      }, { passive: false });

      // Two fingers: pinch to zoom and drag to move, together. The picture point that was under the middle of the two fingers when
      // the gesture began stays under the middle of them. A second finger always cancels a stroke or a Select tap in progress.
      const fingers = new Map();   // touch and pen pointers that are down: id -> { x, y }
      let gesture = null;          // { ids, z0, px0, py0, ux, uy, d0 } while two or more fingers are down
      function twoFingers() {
        const [a, b] = [...fingers.values()];
        return { mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2, d: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) };
      }
      function beginGesture() {
        const t = twoFingers(), c = stageCentre(), v = ed.view;
        gesture = { z0: v.z, px0: v.px, py0: v.py, ux: (t.mx - c.x - v.px) / v.z, uy: (t.my - c.y - v.py) / v.z, d0: t.d };
      }
      function updateGesture() {
        if (!gesture) return;
        const t = twoFingers(), c = stageCentre();
        const z = Math.max(1, Math.min(ZOOM_MAX, gesture.z0 * t.d / gesture.d0));
        setView(z, t.mx - c.x - z * gesture.ux, t.my - c.y - z * gesture.uy);
      }
      // Take back the stroke being drawn as if it never happened: the mask goes back to what it was, and there is no Undo step.
      function cancelStroke() {
        const s = ed.stroke;
        if (!s) return;
        ed.stroke = null;
        if (s.snap) { putRect(s.snap); render(s.snap.x0, s.snap.y0, s.snap.x1, s.snap.y1); }
        try { canvas.releasePointerCapture(s.pointerId); } catch (e) { /* already let go */ }
        refreshButtons();
      }
      // Select acts on the first finger going down. If a second finger follows while it is still down, that was the start of a pinch.
      function takeBackPendingTap() {
        const p = ed.pendingTap;
        ed.pendingTap = null;
        if (!p || ed.lastTap !== p.tap) return;
        const tap = p.tap, old = tap.rect;
        ed.lastTap = null;
        if (!old) return;
        for (let y = old.y0; y < old.y1; y++) mask.set(tap.before.subarray(y * w + old.x0, y * w + old.x1), y * w + old.x0);
        if (tap.stepped) { const st = ed.undo.pop(); ed.undoBytes -= st.data.length; tap.stepped = false; }
        render(old.x0, old.y0, old.x1, old.y1);
        refreshButtons();
      }
      stage.addEventListener("pointerdown", (event) => {
        if (event.pointerType === "mouse" || ed.busy) return;
        const at = { x: event.clientX, y: event.clientY };
        if (event.isPrimary) { fingers.clear(); gesture = null; fingers.set(event.pointerId, at); return; }   // a fresh touch: the normal one-finger flow
        event.preventDefault(); event.stopPropagation();   // another finger never paints or taps
        fingers.set(event.pointerId, at);
        if (fingers.size < 2) return;
        cancelStroke(); takeBackPendingTap();
        beginGesture();
      }, true);
      const onFingerMove = (event) => {
        const f = fingers.get(event.pointerId);
        if (!f) return;
        f.x = event.clientX; f.y = event.clientY;
        if (gesture && fingers.size >= 2) { event.preventDefault(); updateGesture(); }
      };
      const onFingerUp = (event) => {
        if (!fingers.delete(event.pointerId)) return;
        if (ed.pendingTap && ed.pendingTap.pointerId === event.pointerId) ed.pendingTap = null;
        if (fingers.size >= 2) beginGesture(); else gesture = null;   // the finger left over does nothing until it lifts
      };
      document.addEventListener("pointermove", onFingerMove, true);
      document.addEventListener("pointerup", onFingerUp, true);
      document.addEventListener("pointercancel", onFingerUp, true);
      const onResize = () => fit();
      window.addEventListener("resize", onResize);
      fit();
      requestAnimationFrame(fit);   // once the layer is laid out

      // ----- undo -----
      function saveRect(r) {   // copy the part of the mask inside r
        const rw = r.x1 - r.x0, rh = r.y1 - r.y0;
        const data = new Uint8Array(rw * rh);
        for (let y = 0; y < rh; y++) {
          const from = (r.y0 + y) * w + r.x0;
          data.set(mask.subarray(from, from + rw), y * rw);
        }
        return { x0: r.x0, y0: r.y0, x1: r.x1, y1: r.y1, data };
      }
      function saveRectFrom(src, r) {   // the same, from any list the size of the mask (Select keeps one from before its tap)
        const rw = r.x1 - r.x0, rh = r.y1 - r.y0;
        const data = new Uint8Array(rw * rh);
        for (let y = 0; y < rh; y++) {
          const from = (r.y0 + y) * w + r.x0;
          data.set(src.subarray(from, from + rw), y * rw);
        }
        return { x0: r.x0, y0: r.y0, x1: r.x1, y1: r.y1, data };
      }
      function putRect(s) {
        const rw = s.x1 - s.x0, rh = s.y1 - s.y0;
        for (let y = 0; y < rh; y++) mask.set(s.data.subarray(y * rw, (y + 1) * rw), (s.y0 + y) * w + s.x0);
      }
      function pushUndo(step) {
        ed.undo.push(step);
        ed.undoBytes += step.data.length;
        // Over the cap: the oldest steps go, but the newest UNDO_MIN_STEPS always stay.
        while (ed.undo.length > UNDO_MIN_STEPS && ed.undoBytes > UNDO_CAP_BYTES) ed.undoBytes -= ed.undo.shift().data.length;
      }
      // Before a stroke changes the mask in rectangle r, make sure the saved copy covers r. The saved copy only ever grows, and the
      // mask outside it has not been touched yet, so what is copied for the new part is exactly how it was before the stroke.
      function ensureSnap(r) {
        const s = ed.stroke.snap;
        if (!s) { ed.stroke.snap = saveRect(growRect(r, r)); return; }
        if (r.x0 >= s.x0 && r.y0 >= s.y0 && r.x1 <= s.x1 && r.y1 <= s.y1) return;
        const big = growRect({ x0: Math.min(s.x0, r.x0), y0: Math.min(s.y0, r.y0), x1: Math.max(s.x1, r.x1), y1: Math.max(s.y1, r.y1) }, r);
        const next = saveRect(big);                 // the whole new area as it is NOW (right outside the old copy)
        const nw = big.x1 - big.x0, ow = s.x1 - s.x0;
        for (let y = 0; y < s.y1 - s.y0; y++) {     // then lay the old copy back over its own part
          next.data.set(s.data.subarray(y * ow, (y + 1) * ow), (s.y0 + y - big.y0) * nw + (s.x0 - big.x0));
        }
        ed.stroke.snap = next;
      }
      function growRect(r) {
        return { x0: Math.max(0, r.x0 - GROW_MARGIN), y0: Math.max(0, r.y0 - GROW_MARGIN), x1: Math.min(w, r.x1 + GROW_MARGIN), y1: Math.min(h, r.y1 + GROW_MARGIN) };
      }

      // ----- painting -----
      function brushRadius() {
        const shown = canvas.getBoundingClientRect().width || w;
        // In picture pixels. canvas.getBoundingClientRect() includes the zoom, so zooming in makes this smaller: the brush keeps its size
        // on the screen and paints a finer line on the picture. (Never under 1 picture pixel, so a dab always covers something.)
        return Math.max(1, (BRUSH_SCREEN_PX[ed.size] / 2) * (w / shown));
      }
      // One round dab of the brush (or rubber), slightly soft at its edge.
      function stamp(cx, cy, r) {
        const feather = Math.min(Math.max(1.5, r * 0.25), r * 0.6);
        const rect = { x0: Math.max(0, Math.floor(cx - r - 1)), y0: Math.max(0, Math.floor(cy - r - 1)), x1: Math.min(w, Math.ceil(cx + r + 1)), y1: Math.min(h, Math.ceil(cy + r + 1)) };
        if (rect.x1 <= rect.x0 || rect.y1 <= rect.y0) return null;
        ensureSnap(rect);
        const rub = ed.tool === "rubber";
        for (let y = rect.y0; y < rect.y1; y++) {
          const dy = y + 0.5 - cy;
          for (let x = rect.x0; x < rect.x1; x++) {
            const dx = x + 0.5 - cx;
            const d = Math.sqrt(dx * dx + dy * dy);
            if (d >= r) continue;
            const a = d <= r - feather ? 1 : (r - d) / feather;
            const i = y * w + x;
            if (rub) {
              const v = Math.round(mask[i] * (1 - a));
              if (v < mask[i]) mask[i] = v;
            } else {
              const v = Math.round(a * 255);
              if (v > mask[i]) mask[i] = v;
            }
          }
        }
        return rect;
      }
      function pointOnPicture(event) {
        const box = canvas.getBoundingClientRect();
        return { x: (event.clientX - box.left) * w / box.width, y: (event.clientY - box.top) * h / box.height };
      }
      function paintTo(x, y, from) {
        const r = brushRadius();
        let dirty = null;
        const add = (rect) => {
          if (!rect) return;
          dirty = dirty ? { x0: Math.min(dirty.x0, rect.x0), y0: Math.min(dirty.y0, rect.y0), x1: Math.max(dirty.x1, rect.x1), y1: Math.max(dirty.y1, rect.y1) } : rect;
        };
        if (!from) { add(stamp(x, y, r)); }
        else {
          const dx = x - from.x, dy = y - from.y;
          const dist = Math.sqrt(dx * dx + dy * dy);
          const step = Math.max(1, r * 0.3);
          const n = Math.max(1, Math.ceil(dist / step));
          for (let k = 1; k <= n; k++) add(stamp(from.x + dx * k / n, from.y + dy * k / n, r));
        }
        if (dirty) render(dirty.x0, dirty.y0, dirty.x1, dirty.y1);
      }
      function onDown(event) {
        if (ed.busy || ed.stroke || (event.pointerType === "mouse" && event.button !== 0)) return;
        event.preventDefault();
        const pt = pointOnPicture(event);
        if (ed.tool === "select") {   // a tap, not a stroke
          const earlier = ed.lastTap;
          selectAt(pt.x, pt.y);
          ed.pendingTap = ed.lastTap && ed.lastTap !== earlier && event.pointerType !== "mouse" ? { tap: ed.lastTap, pointerId: event.pointerId } : null;
          return;
        }
        ed.lastTap = null;   // the mask is about to change in another way, so the Range slider no longer redoes a tap
        try { canvas.setPointerCapture(event.pointerId); } catch (e) { /* not essential */ }
        ed.stroke = { pointerId: event.pointerId, snap: null, last: pt };
        paintTo(pt.x, pt.y, null);
      }
      function onMove(event) {
        const s = ed.stroke;
        if (!s || s.pointerId !== event.pointerId) return;
        event.preventDefault();
        const events = typeof event.getCoalescedEvents === "function" ? event.getCoalescedEvents() : [];
        for (const e of (events.length ? events : [event])) {
          const pt = pointOnPicture(e);
          paintTo(pt.x, pt.y, s.last);
          s.last = pt;
        }
      }
      function onUp(event) {
        const s = ed.stroke;
        if (!s || s.pointerId !== event.pointerId) return;
        ed.stroke = null;
        if (s.snap) pushUndo(s.snap);
        try { canvas.releasePointerCapture(event.pointerId); } catch (e) { /* already let go */ }
        refreshButtons();
      }
      canvas.addEventListener("pointerdown", onDown);
      canvas.addEventListener("pointermove", onMove);
      canvas.addEventListener("pointerup", onUp);
      canvas.addEventListener("pointercancel", onUp);
      canvas.addEventListener("contextmenu", (event) => event.preventDefault());

      // ----- Select (PE2) -----
      // The small copy of the picture as CIELAB colours, made once, the first time it is needed.
      function ensureSmall() {
        if (ed.small) return ed.small;
        const t0 = performance.now();
        const f = Math.min(1, SELECT_MAX_SIDE / Math.max(w, h));
        const sw = Math.max(1, Math.round(w * f)), sh = Math.max(1, Math.round(h * f));
        const c = document.createElement("canvas");
        c.width = sw; c.height = sh;
        const x = c.getContext("2d", { willReadFrequently: true });
        x.imageSmoothingEnabled = true;
        x.imageSmoothingQuality = "high";
        x.drawImage(ed.img, 0, 0, sw, sh);   // shrinking averages the pixels, so a speck of noise does not decide
        const px = x.getImageData(0, 0, sw, sh).data;
        c.width = 0; c.height = 0;
        ed.small = { sw, sh, lab: toLab(px, sw * sh) };
        ed.labMs = performance.now() - t0;
        return ed.small;
      }
      // Fill from the tap, then add the result to the mask (never taking anything off it). Returns the rectangle of the mask that
      // really changed, or null. tap.before is the whole mask as it was before this tap.
      function selectInto(tap) {
        const { sw, sh, lab } = ed.small;
        const sx = tap.sx, sy = tap.sy;
        const ref = [0, 0, 0];
        let count = 0;
        for (let y = Math.max(0, sy - SEED_RADIUS); y <= Math.min(sh - 1, sy + SEED_RADIUS); y++) {
          for (let x = Math.max(0, sx - SEED_RADIUS); x <= Math.min(sw - 1, sx + SEED_RADIUS); x++) {
            const o = (y * sw + x) * 3;
            ref[0] += lab[o]; ref[1] += lab[o + 1]; ref[2] += lab[o + 2]; count++;
          }
        }
        ref[0] /= count; ref[1] /= count; ref[2] /= count;
        const area = fillSimilar(lab, sw, sh, sx, sy, ref, rangeToTolerance(ed.range));
        const sel = area.sel;
        // Scale up to the full picture. Each picture pixel looks at the four nearest small pixels (bilinear), and the edge is
        // sharpened so it fades over about EDGE_SOFT_PX picture pixels.
        const stepX = w / sw, stepY = h / sh;
        const gain = Math.max(1, Math.max(stepX, stepY) / EDGE_SOFT_PX);
        const fx0 = Math.max(0, Math.floor((area.x0 - 1) * stepX) - 1), fx1 = Math.min(w, Math.ceil((area.x1 + 1) * stepX) + 1);
        const fy0 = Math.max(0, Math.floor((area.y0 - 1) * stepY) - 1), fy1 = Math.min(h, Math.ceil((area.y1 + 1) * stepY) + 1);
        const cols = fx1 - fx0;
        const xa = new Int32Array(cols), xb = new Int32Array(cols), xt = new Float32Array(cols);
        for (let i = 0; i < cols; i++) {
          const u = (fx0 + i + 0.5) / stepX - 0.5;
          const a = Math.floor(u);
          xt[i] = u - a;
          xa[i] = Math.min(sw - 1, Math.max(0, a)); xb[i] = Math.min(sw - 1, Math.max(0, a + 1));
        }
        let cx0 = w, cy0 = h, cx1 = 0, cy1 = 0;
        for (let y = fy0; y < fy1; y++) {
          const v = (y + 0.5) / stepY - 0.5;
          const ya = Math.floor(v), ty = v - ya;
          const r0 = Math.min(sh - 1, Math.max(0, ya)) * sw, r1 = Math.min(sh - 1, Math.max(0, ya + 1)) * sw;
          const row = y * w;
          for (let i = 0; i < cols; i++) {
            const a = sel[r0 + xa[i]], b = sel[r0 + xb[i]], c = sel[r1 + xa[i]], d = sel[r1 + xb[i]];
            let m;
            if (a === b && b === c && c === d) m = a ? 255 : 0;
            else {
              const tx = xt[i];
              const t = ((a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty - 0.5) * gain + 0.5;
              m = t <= 0 ? 0 : t >= 1 ? 255 : Math.round(t * 255);
            }
            const q = row + fx0 + i;
            if (m > mask[q]) {
              mask[q] = m;
              const x = fx0 + i;
              if (x < cx0) cx0 = x; if (x >= cx1) cx1 = x + 1; if (y < cy0) cy0 = y; if (y >= cy1) cy1 = y + 1;
            }
          }
        }
        return cx1 > cx0 ? { x0: cx0, y0: cy0, x1: cx1, y1: cy1 } : null;
      }
      // Run (or redo) a tap. A redo first puts the mask back to how it was before the tap, so Range never adds to its own earlier result.
      function runSelect(tap, redo) {
        const t0 = performance.now();
        const old = tap.rect;
        if (redo && old) {
          for (let y = old.y0; y < old.y1; y++) mask.set(tap.before.subarray(y * w + old.x0, y * w + old.x1), y * w + old.x0);
        }
        if (tap.stepped) { const s = ed.undo.pop(); ed.undoBytes -= s.data.length; tap.stepped = false; }   // this tap is still ONE undo step
        const changed = selectInto(tap);
        if (changed) { pushUndo(saveRectFrom(tap.before, changed)); tap.stepped = true; }
        tap.rect = changed;
        const all = old && changed ? { x0: Math.min(old.x0, changed.x0), y0: Math.min(old.y0, changed.y0), x1: Math.max(old.x1, changed.x1), y1: Math.max(old.y1, changed.y1) } : (changed || old);
        if (all) render(all.x0, all.y0, all.x1, all.y1);
        ed.selectRuns++;
        ed.tapMs = performance.now() - t0;
        refreshButtons();
      }
      function selectAt(x, y) {
        if (!(x >= 0 && y >= 0 && x < w && y < h)) return;   // never outside the picture (this also drops a missing or odd number)
        const t0 = performance.now();
        const sm = ensureSmall();
        const tap = { sx: Math.min(sm.sw - 1, Math.floor(x * sm.sw / w)), sy: Math.min(sm.sh - 1, Math.floor(y * sm.sh / h)), before: mask.slice(), rect: null, stepped: false };
        ed.lastTap = tap;
        runSelect(tap, false);
        ed.tapMs = performance.now() - t0;   // the whole tap, the small copy included the first time
      }
      let redoWanted = false;
      rangeInput.addEventListener("input", () => {
        ed.range = Math.max(0, Math.min(100, Number(rangeInput.value) || 0));
        if (redoWanted) return;
        redoWanted = true;
        requestAnimationFrame(() => {   // several slider moves between two screen updates count as one
          redoWanted = false;
          if (ed.closed || ed.busy || ed.stroke || !ed.lastTap) return;
          runSelect(ed.lastTap, true);
        });
      });

      // ----- the buttons -----
      function anyPainted() {
        for (let i = 0; i < mask.length; i++) if (mask[i]) return true;
        return false;
      }
      function refreshButtons() {
        undoBtn.disabled = ed.undo.length === 0;
        resetBtn.disabled = !anyPainted();
        for (const b of effectChips) b.setAttribute("aria-pressed", String(b.dataset.value === ed.effect));
        for (const b of sizeChips) b.setAttribute("aria-pressed", String(b.dataset.value === ed.size));
        for (const b of toolChips) b.setAttribute("aria-pressed", String(b.dataset.value === ed.tool));
        swatchRow.hidden = ed.effect !== "colour";
        for (const b of swatchBtns) b.setAttribute("aria-pressed", String(b.dataset.key === ed.swatch));
        customWrap.classList.toggle("is-selected", ed.swatch === "custom");
        sizeRow.hidden = ed.tool === "select";
        rangeRow.hidden = ed.tool !== "select";
      }
      // One effect per photo: switching redraws the whole painted area at once (the mask itself does not change).
      for (const b of effectChips) b.addEventListener("click", () => {
        if (ed.busy || ed.stroke || ed.effect === b.dataset.value) return;
        ed.effect = b.dataset.value;
        if (ed.effect === "colour" && !ed.colour) pickSwatch(swatchBtns[0].dataset.key, swatchBtns[0].dataset.hex, true);   // the first swatch is chosen at once
        lastLook = { effect: ed.effect, colour: ed.colour, swatch: ed.swatch };
        render(0, 0, w, h);
        refreshButtons();
      });
      function pickSwatch(key, hex, quiet) {
        ed.swatch = key;
        ed.colour = hexToRgb(hex);
        lastLook = { effect: ed.effect, colour: ed.colour, swatch: ed.swatch };
        if (!quiet) { render(0, 0, w, h); refreshButtons(); }
      }
      for (const b of swatchBtns) b.addEventListener("click", () => {
        if (ed.busy || ed.stroke) return;
        pickSwatch(b.dataset.key, b.dataset.hex);
      });
      customInput.addEventListener("input", () => {
        if (ed.busy || ed.stroke) return;
        pickSwatch("custom", customInput.value);
      });
      customInput.addEventListener("click", () => { if (ed.swatch !== "custom") pickSwatch("custom", customInput.value); });
      for (const b of sizeChips) b.addEventListener("click", () => { ed.size = b.dataset.value; refreshButtons(); });
      for (const b of toolChips) b.addEventListener("click", () => {
        ed.tool = b.dataset.value;
        refreshButtons();
        // Make the small copy for Select just after the chip has been drawn, so the first tap does not have to wait for it.
        if (ed.tool === "select" && !ed.small) requestAnimationFrame(() => setTimeout(() => { if (!ed.closed && !ed.small) ensureSmall(); }, 0));
      });
      undoBtn.addEventListener("click", () => {
        if (ed.busy || ed.stroke) return;
        const s = ed.undo.pop();
        if (!s) return;
        ed.lastTap = null;
        ed.undoBytes -= s.data.length;
        putRect(s);
        render(s.x0, s.y0, s.x1, s.y1);
        refreshButtons();
      });
      resetBtn.addEventListener("click", () => {
        if (ed.busy || ed.stroke || !anyPainted()) return;
        ed.lastTap = null;
        pushUndo(saveRect({ x0: 0, y0: 0, x1: w, y1: h }));   // Reset can be undone too
        mask.fill(0);
        render(0, 0, w, h);
        refreshButtons();
      });

      // ----- closing -----
      let settled = false;
      function close(result) {
        if (settled) return;
        settled = true;
        ed.closed = true;
        window.removeEventListener("resize", onResize);
        document.removeEventListener("keydown", onKey, true);
        document.removeEventListener("pointermove", onFingerMove, true);
        document.removeEventListener("pointerup", onFingerUp, true);
        document.removeEventListener("pointercancel", onFingerUp, true);
        fingers.clear(); gesture = null;
        // Let everything go: the picture, the mask, the undo steps and the canvas itself.
        ed.undo = []; ed.undoBytes = 0; ed.stroke = null;
        ed.base = null; ed.mask = null; ed.blur = null; ed.img = null; ed.small = null; ed.lastTap = null;
        canvas.width = 0; canvas.height = 0;
        root.remove();
        document.body.style.overflow = previousBodyOverflow;
        current = null;
        if (focusBefore && focusBefore.isConnected && typeof focusBefore.focus === "function") { try { focusBefore.focus({ preventScroll: true }); } catch (e) { /* fine */ } }
        if (typeof opts.onState === "function") opts.onState(false);
        resolve(result);
      }
      function skip() { if (!settled && !ed.busy) close({ status: "skip" }); }   // once Done is pressed and the picture is being made, Skip waits for it
      ed.skip = skip;
      function done() {
        if (ed.busy || settled) return;
        if (!anyPainted()) { close({ status: "unchanged" }); return; }
        ed.busy = true;
        doneBtn.disabled = true;
        canvas.toBlob((blob) => {
          // If the picture could not be made, nothing is lost: the photo is kept as it was.
          close(blob ? { status: "edited", blob } : { status: "skip" });
        }, "image/jpeg", JPEG_QUALITY);
      }
      closeBtn.addEventListener("click", skip);
      skipBtn.addEventListener("click", skip);
      doneBtn.addEventListener("click", done);

      // Escape = Skip. Tab goes round the editor's own buttons only. Runs first, so nothing behind sees these keys.
      function onKey(event) {
        if (event.key === "Escape") { event.preventDefault(); event.stopImmediatePropagation(); skip(); return; }
        // Arrow keys move the view while zoomed in (like scrolling: Right shows more of what is to the right). Sliders keep their own arrows.
        if (ed.view.z > 1 && event.key.startsWith("Arrow") && !event.ctrlKey && !event.metaKey && !event.altKey && !(event.target && event.target.tagName === "INPUT")) {
          event.preventDefault();
          const dx = event.key === "ArrowRight" ? -PAN_KEY_PX : event.key === "ArrowLeft" ? PAN_KEY_PX : 0;
          const dy = event.key === "ArrowDown" ? -PAN_KEY_PX : event.key === "ArrowUp" ? PAN_KEY_PX : 0;
          setView(ed.view.z, ed.view.px + dx, ed.view.py + dy);
          return;
        }
        if (event.key === "Tab") {
          const stops = [...root.querySelectorAll("button, input[type=color]")].filter(b => !b.disabled);
          if (!stops.length) return;
          const at = stops.indexOf(document.activeElement);
          const next = event.shiftKey ? (at <= 0 ? stops.length - 1 : at - 1) : (at < 0 || at === stops.length - 1 ? 0 : at + 1);
          event.preventDefault();
          stops[next].focus();
        }
      }
      document.addEventListener("keydown", onKey, true);

      if (ed.swatch === "custom" && ed.colour) customInput.value = "#" + ed.colour.map(v => v.toString(16).padStart(2, "0")).join("");
      if (ed.effect !== "blackout") render(0, 0, w, h);   // nothing painted yet, but keeps the state honest
      refreshButtons();
      closeBtn.focus();
      if (typeof opts.onState === "function") opts.onState(true);
    }));
  }

  window.PhotoEditor = {
    open,
    isOpen() { return !!current; },
    // What the phone's Back arrow does: count as Skip.
    skip() { if (current && current.skip) current.skip(); },
    // Only for the tests: how much the open editor is holding.
    _state() {
      if (!current) return null;
      return { w: current.w, h: current.h, undoSteps: current.undo.length, undoBytes: current.undoBytes, tool: current.tool, size: current.size, effect: current.effect, colour: current.colour, swatch: current.swatch, blurBuilt: !!current.blur, range: current.range, tapMs: current.tapMs, labMs: current.labMs, selectRuns: current.selectRuns, painted: countPainted(current.mask), zoom: current.view.z, panX: current.view.px, panY: current.view.py };
    },
    UNDO_CAP_BYTES, UNDO_MIN_STEPS,
  };
})();
