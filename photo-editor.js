// PE1b: the photo editor, part 1b. A full-screen layer where you paint over the background of a photo to black it out.
// PE1c: a second effect, Blur. One effect per photo; switching it redraws the whole painted area from the same mask.
//
// How it is built (on purpose, because later parts add to it):
//   - The picture is never changed while you paint. What you paint goes into a MASK: a plain list with one number per pixel
//     (0 = not painted, 255 = fully painted), no canvas inside it. The screen shows the picture with the effect applied
//     through the mask. The rubber simply takes paint off the mask, which puts the original picture back.
//     (Tap-select, reopening the editor later and more effects add to this same mask.)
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
  const JPEG_QUALITY = 0.82;              // the same as the app's own full-size pictures
  // Brush sizes are how wide the brush looks ON THE SCREEN (in CSS pixels), so small feels the same on any picture.
  const BRUSH_SCREEN_PX = { small: 12, medium: 28, large: 56 };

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
  };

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
        tool: "brush",          // "brush" or "rubber"
        size: "medium",
        undo: [],               // saved rectangles of the mask, oldest first
        undoBytes: 0,
        stroke: null,           // the stroke being drawn: { pointerId, snap, last }
        busy: false,
        closed: false,
      };
      current = ed;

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
      top.append(title, closeBtn);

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
      const sizeRow = el("div", "pe-row");
      sizeRow.setAttribute("role", "group");
      sizeRow.setAttribute("aria-label", "Brush size");
      const sizeLabel = el("span", "pe-label", "Brush size");
      const sizeChips = [["Small", "small"], ["Medium", "medium"], ["Large", "large"]].map(([t, v]) => makeChip(t, "size", v));
      sizeRow.append(sizeLabel, ...sizeChips);
      const toolRow = el("div", "pe-row");
      toolRow.setAttribute("role", "group");
      toolRow.setAttribute("aria-label", "Tool");
      const toolChips = [["Brush", "brush"], ["Rubber", "rubber"]].map(([t, v]) => makeChip(t, "tool", v));
      toolRow.append(...toolChips);

      const buttonRow = el("div", "pe-row pe-buttons");
      const makeButton = (label, cls) => { const b = el("button", cls, label); b.type = "button"; return b; };
      const undoBtn = makeButton("Undo", "plain-button");
      const resetBtn = makeButton("Reset", "plain-button");
      const skipBtn = makeButton("Skip", "plain-button");
      const doneBtn = makeButton("Done", "primary-button");
      buttonRow.append(undoBtn, resetBtn, skipBtn, doneBtn);

      controls.append(effectRow, sizeRow, toolRow, buttonRow);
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

      // Make the picture as big as the screen allows, keeping its shape.
      function fit() {
        const box = stage.getBoundingClientRect();
        const fitScale = Math.min(box.width / w, box.height / h);
        if (!(fitScale > 0)) return;
        canvas.style.width = Math.max(1, Math.floor(w * fitScale)) + "px";
        canvas.style.height = Math.max(1, Math.floor(h * fitScale)) + "px";
      }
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
        return Math.max(2, (BRUSH_SCREEN_PX[ed.size] / 2) * (w / shown));   // in picture pixels
      }
      // One round dab of the brush (or rubber), slightly soft at its edge.
      function stamp(cx, cy, r) {
        const feather = Math.max(1.5, r * 0.25);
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
        try { canvas.setPointerCapture(event.pointerId); } catch (e) { /* not essential */ }
        const pt = pointOnPicture(event);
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
      }
      // One effect per photo: switching redraws the whole painted area at once (the mask itself does not change).
      for (const b of effectChips) b.addEventListener("click", () => {
        if (ed.busy || ed.stroke || ed.effect === b.dataset.value) return;
        ed.effect = b.dataset.value;
        render(0, 0, w, h);
        refreshButtons();
      });
      for (const b of sizeChips) b.addEventListener("click", () => { ed.size = b.dataset.value; refreshButtons(); });
      for (const b of toolChips) b.addEventListener("click", () => { ed.tool = b.dataset.value; refreshButtons(); });
      undoBtn.addEventListener("click", () => {
        if (ed.busy || ed.stroke) return;
        const s = ed.undo.pop();
        if (!s) return;
        ed.undoBytes -= s.data.length;
        putRect(s);
        render(s.x0, s.y0, s.x1, s.y1);
        refreshButtons();
      });
      resetBtn.addEventListener("click", () => {
        if (ed.busy || ed.stroke || !anyPainted()) return;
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
        // Let everything go: the picture, the mask, the undo steps and the canvas itself.
        ed.undo = []; ed.undoBytes = 0; ed.stroke = null;
        ed.base = null; ed.mask = null; ed.blur = null; ed.img = null;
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
        if (event.key === "Tab") {
          const stops = [...root.querySelectorAll("button")].filter(b => !b.disabled);
          if (!stops.length) return;
          const at = stops.indexOf(document.activeElement);
          const next = event.shiftKey ? (at <= 0 ? stops.length - 1 : at - 1) : (at < 0 || at === stops.length - 1 ? 0 : at + 1);
          event.preventDefault();
          stops[next].focus();
        }
      }
      document.addEventListener("keydown", onKey, true);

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
      return { w: current.w, h: current.h, undoSteps: current.undo.length, undoBytes: current.undoBytes, tool: current.tool, size: current.size, effect: current.effect, blurBuilt: !!current.blur };
    },
    UNDO_CAP_BYTES, UNDO_MIN_STEPS,
  };
})();
