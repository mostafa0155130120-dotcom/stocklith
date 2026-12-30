"""Page rendering, local OCR and independent quantity/cost evidence."""

import base64
import io
import re
import subprocess
import tempfile
import threading
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter

mutex = threading.Lock()


def jpeg(image):
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "JPEG", quality=94)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def render(raw):
    with mutex:
        if raw.startswith(b"%PDF"):
            import pypdfium2 as pdf

            with pdf.PdfDocument(raw) as doc:
                if len(doc) > 12:
                    raise ValueError("pages")
                return [
                    jpeg(page.render(scale=1900 / max(page.get_size())).to_pil()) for page in doc
                ]
        im = Image.open(io.BytesIO(raw))
        if im.width * im.height > 45000000:
            raise ValueError("resolution")
        im = ImageOps.exif_transpose(im)
        im.thumbnail((2100, 2100))
        return [jpeg(im)]


def enhance(image):
    gray = ImageOps.autocontrast(image.convert("L"), cutoff=0.2)
    thumb = gray.copy()
    thumb.thumbnail((700, 700))

    def alignment(angle):
        lines = np.array(thumb.rotate(angle, fillcolor=255)) < 130
        return lines.sum(axis=1).var()

    angle = max([0] + [j / 2 for j in range(-10, 11)], key=alignment)
    if angle and alignment(angle) > alignment(0) * 1.15:
        gray = gray.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor=255)
    box = gray.point(lambda v: 255 if v < 150 else 0).getbbox()
    if box:
        l, t, r, b = box
        if (r - l) * (b - t) > 0.18 * gray.width * gray.height:
            gray = gray.crop(
                (max(0, l - 42), max(0, t - 42), min(gray.width, r + 42), min(gray.height, b + 42))
            )
    return gray.filter(ImageFilter.UnsharpMask(radius=1, percent=85))


def parse(tsv):
    lines = {}
    for line in tsv.splitlines():
        cells = line.split("\t")
        if len(cells) != 12 or cells[0] != "5":
            continue
        x, y, w, h = map(int, cells[6:10])
        word = (
            cells[-1]
            .strip("\u200f\u200e ")
            .translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,"))
        )
        lines.setdefault(tuple(cells[1:5]), []).append((x + w / 2, y, y + h, word))
    headers = {}
    rows = []
    for words in lines.values():
        numbers = []
        for x, _, _, word in words:
            token = word.lower().strip(".:")
            if token in (
                "qty",
                "qnty",
                "qty.",
                "quantity",
                "count",
                "quant",
                "units",
                "الكمية",
                "الكميه",
                "العدد",
                "عدد",
                "كمية",
            ):
                headers["qty"] = x
            if token in (
                "price",
                "cost",
                "rate",
                "unitprice",
                "سعر",
                "سعرالوحدة",
                "السعر",
                "تكلفة",
                "سعرالوحده",
            ):
                headers["cost"] = x
            if token in (
                "total",
                "amount",
                "subtotal",
                "الاجمالي",
                "الإجمالي",
                "الاجمالى",
                "القيمة",
            ):
                headers["total"] = x
            if re.fullmatch(r"\d+(?:\.\d+)?", word.replace(",", "")):
                numbers.append((x, float(word.replace(",", ""))))
        if len(numbers) < 3:
            continue
        candidates = []
        for x, q in numbers:
            for y, p in numbers:
                if x == y or not q.is_integer() or q <= 0 or p <= 0:
                    continue
                for z, amount in numbers:
                    if z in (x, y) or abs(q * p - amount) > 0.02:
                        continue
                    # Locate the quantity by its own header. Bidirectional invoices
                    # can reverse the order of the price and total within a row.
                    distance = sum(
                        abs(headers[k] - pos)
                        for k, pos in [("qty", x), ("cost", y), ("total", z)]
                        if k in headers
                    )
                    # Preserve column adjacency even if the entire numeric group
                    # was mirrored by mixed Arabic and Latin typesetting.
                    if all(k in headers for k in ("qty", "cost", "total")):

                        def middle(a, b, c):
                            return sorted(range(3), key=(a, b, c).__getitem__)[1]

                        if middle(x, y, z) != middle(
                            headers["qty"], headers["cost"], headers["total"]
                        ):
                            distance += 10000
                    candidates.append((distance, int(q), p, amount))
        if candidates:
            distance, qty, price, total = min(candidates)
            # Learn alignment from decisive rows. Right-aligned columns can
            # shift the midpoint a few pixels for longer numbers.
            positions = sorted(
                set((abs(headers.get("qty", x) - x), x) for x, n in numbers if n in (qty, price))
            )
            if "qty" in headers and len(positions) > 1 and positions[1][0] - distance > 10:
                headers["qty"] = positions[0][1]
            rows.append(
                dict(
                    qty=qty,
                    cost=price,
                    total=total,
                    located="qty" in headers and "cost" in headers and distance < 10000,
                    top=min(w[1] for w in words),
                    bottom=max(w[2] for w in words),
                    text=" ".join(w[3] for w in words),
                )
            )
    return rows


def printed_numbers(image, *, threshold=0.10, latin=False):
    """Conservative second opinion for separated Arabic-Indic glyphs on printed forms."""
    from PIL import ImageFont, ImageDraw

    def spans(mask, gap):
        ids = np.flatnonzero(mask)
        return [
            (int(s[0]), int(s[-1]) + 1)
            for s in np.split(ids, np.where(np.diff(ids) > gap)[0] + 1)
            if len(s)
        ]

    def bounds(m):
        y, x = np.where(m)
        return m[y.min() : y.max() + 1, x.min() : x.max() + 1]

    def vector(m):
        h, w = m.shape
        t = np.asarray(Image.fromarray(m.astype("uint8") * 255).resize((16, 24)), dtype=float) / 255
        return np.r_[t.flatten(), np.log(w / h) * 5]

    templates = []
    labels = []
    for face in ["arialbd", "arial", "tahomabd", "tahoma", "segoeui"]:
        try:
            font = ImageFont.truetype("C:/Windows/Fonts/" + face + ".ttf", 52)
        except OSError:
            continue
        for c in "0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ" if latin else "٠١٢٣٤٥٦٧٨٩٫٬-":
            im = Image.new("L", (100, 110))
            ImageDraw.Draw(im).text((10, 10), c, font=font, fill=255)
            templates.append(vector(bounds(np.array(im) > 128)))
            labels.append(c)
    if not templates:
        return []
    templates = np.stack(templates)
    a = np.asarray(image.convert("L")) < 125
    lines = spans(a.any(axis=1), 5)
    if len(lines) > 140:
        return []
    out = []
    for y, b in lines:
        h = b - y
        if h < 10:
            continue
        line = a[y:b]
        groups = []
        last = 0
        for left, right in spans(line.any(axis=0), int(h * 0.61)):
            chars = spans(line[:, left:right].any(axis=0), 1)
            if len(chars) > 28:
                continue
            digits = ""
            for x, z in chars:
                m = bounds(line[:, left + x : left + z])
                diff = np.mean((templates - vector(m)) ** 2, axis=1)
                i = diff.argmin()
                char = labels[i]
                if (
                    (
                        diff[i] > threshold
                        and not (char == "-" and m.shape[1] >= 2 * m.shape[0] and diff[i] < 0.22)
                    )
                    or (char in "٠٫٬" and m.shape[0] > h * 0.55)
                    or (char in "١٢٣٤٥٦٧٨٩" and m.shape[0] < h * 0.36)
                ):
                    digits = digits + "?"
                    continue
                digits += char
            # Right-to-left labels can touch a number. Only separate a long
            # leading numeric run from a cluster of unrecognised label glyphs.
            prefix = re.fullmatch(r"([٠-٩٫٬]{3,})[?]{2,}[?١]*", digits)
            digits = prefix[1] if prefix else digits.strip("?")
            if "?" in digits:
                continue
            if digits == "٠" and groups and left - last < h * 0.65:
                groups[-1] = (groups[-1][0], groups[-1][1] + "0")
            elif digits:
                groups.append(
                    (left, digits.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")))
                )
            last = right
        if groups:
            out.append((y, b, groups))
    return out


def printed_rows(img, tsv, catalog):
    import itertools

    original = []
    for line in tsv.splitlines():
        row = line.split("\t")
        if len(row) == 12 and row[0] == "5":
            original.append(
                (int(row[6]), int(row[7]) + int(row[9]) / 2, row[11].strip("\u200e\u200f :"))
            )
    headers = {}
    for x, y, w in original:
        if w in ("العدد", "الكمية", "كمية", "العد", "الكميةالعدد"):
            headers["qty"] = x
        if w in ("السعر", "سعر", "سعرالوحدة"):
            headers["cost"] = x
        if w in ("الإجمالي", "الاجمالي", "اجمالي"):
            headers.setdefault("total", x)
    rows = []
    meta = {}
    # Read numeric and alphanumeric columns separately to avoid 0/O and 1/I confusion.
    latin = {y: values for y, _, values in printed_numbers(img, threshold=0.145, latin=True)}
    strict = {y: values for y, _, values in printed_numbers(img)}
    for top, bottom, fields in printed_numbers(img, threshold=0.145):
        strong = dict(strict.get(top, []))
        fields = [(x, strong.get(x, val)) for x, val in fields]
        for x, val in latin.get(top, []):
            if re.fullmatch(r"\d{2}-\d{2}-\d{4}|\d{4}-\d{2}-\d{2}", val):
                meta["date"] = val
        words = " ".join(w for x, y, w in original if top - 4 <= y <= bottom + 4)
        if "العدد" in words and "السعر" in words:
            continue
        numbers = []
        code = ""
        for x, val in fields:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{2}-\d{2}-\d{4}", val):
                meta["date"] = val
                continue
            if re.fullmatch(r"\d+-\d+", val):
                rev = "-".join(reversed(val.split("-")))
                code = rev if rev in catalog.codes and val not in catalog.codes else val
            if re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?", val):
                numbers.append((x, float(val.replace(",", ""))))
        known = [
            val
            for _, val in latin.get(top, [])
            if re.search("[A-Z]", val)
            and any(ch.isdigit() for ch in val)
            and catalog.codes.get(val.casefold())
        ]
        if not code and len(known) == 1:
            code = known[0]
        if len(numbers) == 1:
            n = numbers[0][1]
            if "فاتور" in words and n.is_integer():
                meta["number"] = str(int(n))
            if "جمال" in words and rows:
                meta["total"] = str(n)
        if not 3 <= len(numbers) <= 6 or "qty" not in headers or "cost" not in headers:
            continue
        candidates = []
        for (x, q), (y, c), (z, t) in itertools.permutations(numbers, 3):
            if q <= 0 or not q.is_integer() or c <= 0 or abs(q * c - t) > 0.005:
                continue
            dist = (
                abs(x - headers["qty"])
                + abs(y - headers["cost"])
                + abs(z - headers.get("total", z))
            )
            candidates.append((dist, int(q), c, t))
        if not candidates:
            continue
        dist, q, c, t = min(candidates)
        if dist > img.width * 0.15 or sum(v[0] == dist for v in candidates) > 1:
            continue
        rows.append(
            dict(
                top=top,
                bottom=bottom,
                qty=q,
                cost=c,
                total=t,
                text=code + " " + words,
                located=True,
                printed=True,
            )
        )
    # A Latin-only date can be the sole readable field on that line.
    for y, values in latin.items():
        if any(abs(y - oy) < 55 and "فاتور" in word for _, oy, word in original):
            for _, value in values:
                if re.fullmatch(r"\d{2}-\d{2}-\d{4}|\d{4}-\d{2}-\d{2}", value):
                    meta.setdefault("date", value)
    return rows, meta


def scan(image):
    from invoice_reader import recognize

    return parse(recognize(image)["tsv"])


def read(shop, photo):
    import orders

    image = Image.open(io.BytesIO(base64.b64decode(photo.split(",")[-1], validate=True)))
    if image.width * image.height > 10000000:
        raise ValueError("resolution")
    image = enhance(image)
    try:
        ocr = scan(image)
    except (OSError, subprocess.SubprocessError):
        ocr = []
    try:
        data = orders.extract(shop, photo)
    except Exception:
        if not ocr:
            raise
        import hashlib

        data = dict(
            supplier="",
            number="",
            total=0,
            lines=[],
            digest=hashlib.sha256(base64.b64decode(photo.split(",")[-1])).hexdigest(),
        )
    lines = data["lines"]
    data["issues"] = []
    from PIL import ImageStat

    if min(image.size) < 530 or ImageStat.Stat(image.convert("L")).stddev < 22:
        data["issues"].append("جودة الصورة ضعيفة. راجع الأصل أو صوّر تاني بإضاءة أحسن.")
    if not ocr:
        data["issues"].append("القراءة المستقلة مش واضحة، قارن كل سطر بالصورة.")
    elif len(ocr) != len(lines):
        data["issues"].append("عدد السطور مختلف بين القراءتين. راجع السطور الناقصة والمكررة.")
    for i, proof in enumerate(ocr):
        matches = [
            line
            for line in lines
            if abs(line["total"] - proof["total"]) < 0.02 and not line.get("proof")
        ]
        if len(matches) == 1:
            line = matches[0]
        elif len(ocr) == len(lines) and not lines[i].get("proof"):
            line = lines[i]
        else:
            line = dict(
                code="",
                name=proof["text"],
                qty=proof["qty"],
                cost=proof["cost"],
                total=proof["total"],
                warning=True,
            )
            lines.append(line)
        proof["crop"] = jpeg(
            image.crop(
                (0, max(0, proof["top"] - 14), image.width, min(image.height, proof["bottom"] + 14))
            )
        )
        line["proof"] = proof
        line["warning"] = bool(
            line.get("warning")
            or not proof["located"]
            or line["qty"] != proof["qty"]
            or line["cost"] != proof["cost"]
        )
        # Only prefer a mirrored pair when the row total agrees, the columns
        # are located and the vision interpretation looks inverted.
        if (
            proof["located"]
            and line["qty"] > line["cost"]
            and line["qty"] == proof["cost"]
            and line["cost"] == proof["qty"]
            and abs(line["total"] - proof["total"]) < 0.01
        ):
            line.update(qty=proof["qty"], cost=proof["cost"], warning=True)
    for row in lines:
        proof = row.get("proof")
        row["confidence"] = (
            "مراجعة"
            if row.get("warning") or not proof or not proof["located"]
            else "اتفاق القراءتين"
        )
        if not proof:
            row["warning"] = True
    return data
