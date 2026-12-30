// A second opinion on separated printed Arabic-Indic glyphs. Never posts inventory.
async function printedDraft(data, raw, items) {
  if (!/[ء-ي]/.test(raw)) return "";
  const img = new Image();
  img.src = data;
  await img.decode();
  if (img.width * img.height > 12000000) return "";
  function canvas(w, h) {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    return c.getContext("2d", { willReadFrequently: true });
  }
  function mask(ctx) {
    const { width: w, height: h } = ctx.canvas,
      d = ctx.getImageData(0, 0, w, h).data,
      a = new Uint8Array(w * h);
    for (let i = 0; i < a.length; i++)
      a[i] = d[4 * i + 3] > 128 && d[4 * i + 1] < 130 ? 1 : 0;
    return a;
  }
  function runs(a, gap) {
    const spans = [];
    for (let i = 0; i < a.length; i++)
      if (a[i]) {
        let last = spans.at(-1);
        if (!last || i - last[1] + 1 > gap) spans.push([i, i + 1]);
        else last[1] = i + 1;
      }
    return spans;
  }
  function vec(a, w, l, r, t, b) {
    let x0 = r,
      x1 = l,
      y0 = b,
      y1 = t;
    for (let y = t; y < b; y++)
      for (let x = l; x < r; x++)
        if (a[y * w + x]) {
          x0 = Math.min(x0, x);
          x1 = Math.max(x1, x + 1);
          y0 = Math.min(y0, y);
          y1 = Math.max(y1, y + 1);
        }
    const h = y1 - y0,
      dx = x1 - x0,
      v = new Float32Array(385);
    for (let y = 0; y < 24; y++)
      for (let x = 0; x < 16; x++)
        v[y * 16 + x] =
          a[
            (y0 + Math.floor(((y + 0.5) * h) / 24)) * w +
              x0 +
              Math.floor(((x + 0.5) * dx) / 16)
          ];
    v[384] = 5 * Math.log(dx / h);
    return { v, h };
  }
  const templates = [],
    latin = [];
  for (const font of [
    "bold 44px Arial",
    "44px Arial",
    "bold 44px Tahoma",
    "44px Tahoma",
    "44px Segoe UI",
  ]) {
    const c = canvas(100, 100);
    c.font = font;
    for (const char of "٠١٢٣٤٥٦٧٨٩٫٬-0123456789.ABCDEFGHIJKLMNOPQRSTUVWXYZ") {
      c.clearRect(0, 0, 100, 100);
      c.fillText(char, 10, 65);
      const entry = [char, vec(mask(c), 100, 0, 100, 0, 100).v];
      if ("٠١٢٣٤٥٦٧٨٩٫٬-".includes(char)) templates.push(entry);
      if (char.charCodeAt(0) < 128) latin.push(entry);
    }
  }
  const w = img.width,
    h = img.height,
    c = canvas(w, h);
  c.drawImage(img, 0, 0);
  // Project sparse ink onto rows. Deskew only with clear evidence and
  // keep the original image unchanged for human review.
  const pixels = mask(c),
    points = [];
  for (let i = 0; i < pixels.length && points.length < 50000; i += 3)
    if (pixels[i]) points.push(i % w, Math.floor(i / w));
  function concentration(slope) {
    const margin = Math.ceil(w / 10),
      bins = new Uint32Array(h + 2 * margin);
    let sum = 0;
    for (let k = 0; k < points.length; k += 2) {
      const y = margin + Math.round(points[k + 1] - slope * points[k]);
      sum += 2 * bins[y]++ + 1;
    }
    return sum;
  }
  let slope = 0,
    high = concentration(0) * 1.1;
  for (let i = -40; i <= 40; i++) {
    const t = Math.tan((i * Math.PI) / 1800),
      score = concentration(t);
    if (score > high) {
      high = score;
      slope = t;
    }
  }
  if (slope) {
    c.clearRect(0, 0, w, h);
    c.translate(w / 2, h / 2);
    c.rotate(-Math.atan(slope));
    c.drawImage(img, -w / 2, -h / 2);
  }
  const a = slope ? mask(c) : pixels,
    ys = new Uint8Array(h);
  for (let i = 0; i < a.length; i++) if (a[i]) ys[Math.floor(i / w)] = 1;
  const lines = runs(ys, 5),
    out = [];
  if (lines.length > 120) return "";
  const lookup = new Set(Object.values(items).map((x) => x.code));
  const printedCodes = new Set(raw.toUpperCase().match(/[A-Z0-9-]{4,}/g) || []);
  for (const [top, bottom] of lines) {
    const height = bottom - top,
      xs = new Uint8Array(w);
    if (height < 10 || height > 180) continue;
    for (let y = top; y < bottom; y++)
      for (let x = 0; x < w; x++) if (a[y * w + x]) xs[x] = 1;
    const fields = [],
      codes = new Set();
    for (const [left, right] of runs(xs, Math.floor(height * 0.61))) {
      const chars = runs(xs.slice(left, right), 1);
      if (chars.length > 25) continue;
      let text = "",
        ascii = "";
      for (const [i, j] of chars) {
        const d = vec(a, w, left + i, left + j, top, bottom);
        let score = Infinity,
          choice = "";
        for (const [char, v] of templates) {
          let error = 0;
          for (let k = 0; k < 385; k++) error += (v[k] - d.v[k]) ** 2;
          if (error < score) {
            score = error;
            choice = char;
          }
        }
        let best = 70,
          symbol = "?";
        for (const [char, v] of latin) {
          let error = (v[384] - d.v[384]) ** 2;
          for (let k = 0; k < 384 && error < best; k++)
            error += (v[k] - d.v[k]) ** 2;
          if (error < best) {
            best = error;
            symbol = char;
          }
        }
        if (d.h < height * 0.28 && symbol !== "-") symbol = ".";
        ascii += symbol;
        const small = "٠٫٬".includes(choice);
        text +=
          score > (choice === "٬" ? 78 : 67) ||
          (small && d.h > height * 0.55) ||
          (!small && choice !== "-" && d.h < height * 0.36)
            ? "?"
            : choice;
      }
      // Resolve O/0 only when the other reader and catalogue agree.
      if (!lookup.has(ascii) && /[O0]/.test(ascii)) {
        const agreed = [...printedCodes].filter(
          (v) =>
            lookup.has(v) &&
            v.replaceAll("O", "0") === ascii.replaceAll("O", "0"),
        );
        if (agreed.length === 1) ascii = agreed[0];
      }
      if (lookup.has(ascii) && /[A-Z]/.test(ascii) && /\d/.test(ascii)) {
        codes.add(ascii);
        continue;
      }
      text = text
        .replace(/^([٠-٩٫٬]{3,})\?{2,}[?١]*$/, "$1")
        .replace(/^\?+|\?+$/g, "")
        .replace(/[٠-٩]/g, (n) => "٠١٢٣٤٥٦٧٨٩".indexOf(n))
        .replace(/٫/g, ".")
        .replace(/٬/g, ",");
      if (/^\d{2}-\d{2}-\d{4}$|^\d{4}-\d{2}-\d{2}$/.test(ascii))
        fields.push(ascii);
      else if (
        /^\d+(?:\.\d{1,2})?$/.test(ascii) &&
        (!text || text.includes("?") || ascii.includes(".")) &&
        raw.includes(ascii)
      )
        fields.push(ascii);
      else if (text && !text.includes("?")) fields.push(text);
    }
    if (!fields.length) continue;
    let code = fields.find((s) => /^\d+-\d+$/.test(s));
    if (!code && codes.size === 1) code = [...codes][0];
    if (code && /^\d+-\d+$/.test(code)) {
      const rev = code.split("-").reverse().join("-");
      if (lookup.has(rev) && !lookup.has(code)) code = rev;
    }
    const nums = fields
      .filter((s) => /^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(s))
      .map((s) => +s.replaceAll(",", ""));
    if (nums.length === 3) {
      if (Math.abs(nums[0] * nums[1] - nums[2]) > 0.005) nums.reverse();
      if (
        nums.every((x) => x > 0) &&
        nums[0] !== nums[1] &&
        Number.isInteger(nums[0]) &&
        Math.abs(nums[0] * nums[1] - nums[2]) < 0.005
      )
        out.push((code || "بند") + " " + nums.join(" "));
    } else if (nums.length === 1 || fields.some((x) => /^\d+-\d+-\d+$/.test(x)))
      if (fields.some((v) => v.length >= 3))
        out.push("راجع " + fields.join(" "));
  }
  return out.join("\n");
}
