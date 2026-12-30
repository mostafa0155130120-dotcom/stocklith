"""Local invoice pass. One serial OCR worker with a deadline, never a purchase decision."""

import atexit, json, threading, subprocess, tempfile, time, io, re, base64, hashlib, queue, datetime
from pathlib import Path
from PIL import Image, ImageStat
from fastapi import HTTPException

lock = threading.Lock()
worker = None


def stop():
    global worker
    if worker and worker.poll() is None:
        worker.kill()
        worker.wait()
    worker = None


atexit.register(stop)


def recognize(image, mode=6):
    global worker
    with lock, tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "page.png"
        image.save(path, compress_level=1)
        if worker is None or worker.poll() != None:
            exe = Path(__file__).parent / "runtime/node.exe"
            worker = subprocess.Popen(
                [str(exe) if exe.exists() else "node", "ocr.cjs"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        out = queue.Queue()

        def read(stream):
            out.put(stream.readline())

        threading.Thread(target=read, args=(worker.stdout,), daemon=True).start()
        try:
            worker.stdin.write((json.dumps(dict(path=str(path), mode=mode)) + "\n").encode())
            worker.stdin.flush()
            row = json.loads(out.get(timeout=22))
            if not row.get("tsv"):
                raise ValueError()
            return row
        except queue.Empty:
            stop()
            raise HTTPException(
                504, "انتهت مهلة قراءة الأعمدة. الصورة محفوظة في المسودة، جرب صفحة واحدة."
            )
        except (OSError, ValueError):
            stop()
            raise HTTPException(
                503, "محرك القراءة المحلي متوقف. أعد المحاولة أو أدخل البنود يدويًا."
            )


def extract(s, photo, deep=False):
    p = s.paper
    t = time.perf_counter()
    try:
        raw = base64.b64decode(photo.split(",")[-1], validate=True)
        img = Image.open(io.BytesIO(raw))
        if img.width * img.height > 12000000:
            raise HTTPException(413, "استخدم رفع الصفحات لتصغير الملف.")
        img = p.enhance(img)
    except (OSError, ValueError):
        raise HTTPException(422, "تعذر فك ترميز الصورة، اختار JPEG أو PNG.")
    start = time.perf_counter()
    if deep:
        if not s.model_ready():
            raise HTTPException(503, "موديل الرؤية مش محمّل. استخدم القراءة السريعة.")
        try:
            r = p.read(s, photo)
        except (TimeoutError, subprocess.TimeoutExpired):
            raise HTTPException(504, "انتهت مهلة الموديل. استخدم القراءة السريعة.")
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, "قراءة الموديل رجعت بيانات ناقصة، راجع المسودة.")
        except OSError:
            raise HTTPException(503, "تعذر الاتصال بمحرك الرؤية المحلي.")
        r["timing"] = {"vision": round(time.perf_counter() - start, 2)}
        return r
    result = recognize(img)
    recognized = time.perf_counter()
    rows = p.parse(result["tsv"])
    text = (
        result["text"]
        .translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,"))
        .replace("\u200f", "")
    )

    def get(pattern):
        m = re.search(pattern, text, re.I | re.M)
        return m[1].strip() if m else ""

    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    data = dict(
        digest=hashlib.sha256(raw).hexdigest(),
        supplier=get(r"^(?:supplier|vendor|المورد|اسم المورد)[ :\-]+([^\n]{2,70})"),
        number=get(r"(?:Invoice(?: No\.?)?|رقم الفاتور[ةه]|فاتور[ةه])[ #:\-]+([0-9A-Za-z/_-]+)"),
        date=get(r"(\d{1,4}[./-]\d{1,2}[./-]\d{2,4})"),
        discount=get(r"(?:discount|خصم)[ :]+([\d.]+)"),
        tax=get(r"(?:vat|tax|ضريب[ةه])[ :]+([\d.]+)"),
        total=get(r"^(?:grand total|total|الإجمالي|الاجمالي)[ :]+([\d.]+)"),
        lines=[],
        issues=[],
    )
    if re.search("[ء-ي]", text) and hasattr(p, "printed_rows"):
        try:
            printed, meta = p.printed_rows(img, result["tsv"], s.brain.catalog)
            # Never discard primary rows. Keep disagreeing fields for human review.
            if not rows and printed:
                data.update(number="", total="", date="")
                data.update(meta)
            elif printed and meta.get("total") and not data["total"]:
                data["total"] = meta["total"]
            elif (
                rows
                and meta.get("date")
                and not re.fullmatch(r"(?:\d{4}.\d\d.\d\d|\d\d.\d\d.\d{4})", data["date"])
            ):
                data["date"] = meta["date"]
            for extra in printed:
                same = next(
                    (
                        r
                        for r in rows
                        if min(extra["bottom"], r["bottom"]) > max(extra["top"], r["top"])
                    ),
                    None,
                )
                if same is None:
                    rows.append(extra)
                elif any(same[k] != extra[k] for k in ("qty", "cost", "total")):
                    same["located"] = False
                    data["issues"].append("قراءتين مختلفتين لنفس البند. راجع الأصل.")
            rows.sort(key=lambda r: r["top"])
            if printed:
                data["issues"].append("راجع أرقام الأعمدة والكود من الصورة")
        except (ValueError, IndexError, OSError):
            data["issues"].append("تعذرت مراجعة شكل الأرقام.")
    if data["date"]:
        import validation

        try:
            data["date"] = validation.date(data["date"])
        except validation.HTTPException:
            data["issues"].append("تاريخ غير صالح، راجع الورقة • " + data["date"])
            data["date"] = ""
    for proof in rows:
        if len(data["lines"]) >= 120:
            data["issues"].append("أكتر من ١٢٠ سطر. قسّم الصفحة وراجع الناقص.")
            break
        words = proof["text"].split()
        code = next(
            (
                w
                for w in words
                if re.fullmatch(
                    r"\d+(?:[-/]\d+)+|\d+\.\d{3,}|0\d{4,}|(?=.*[A-Za-z])(?=.*[0-9])[a-zA-Z0-9./-]+",
                    w,
                )
            ),
            "",
        )
        name = " ".join(w for w in words if w != code and not re.fullmatch("[0-9.,]+", w))
        proof["crop"] = p.jpeg(
            img.crop(
                (0, max(0, proof["top"] - 10), img.width, min(img.height, proof["bottom"] + 10))
            )
        )
        ok = proof["located"] and proof["qty"] != proof["cost"]
        data["lines"].append(
            dict(
                name=name,
                code=code,
                qty=proof["qty"] if ok else "",
                cost=proof["cost"] if ok else "",
                total=proof["total"],
                proof=proof,
                confidence="العناوين متطابقة" if ok else "ترتيب غير مؤكد",
                warning=not ok or proof.get("printed", False),
            )
        )
    data["incomplete"] = not rows or any(x["warning"] for x in data["lines"])
    if data["incomplete"]:
        data["issues"].append("قراءة غير مكتملة • راجع العدد وسعر الوحدة من الأصل")
    if not rows:
        data["unverified"] = {k: data[k] for k in ("total", "number")}
        data["number"] = data["total"] = ""
    for line in data["lines"]:
        line["confidenceByField"] = {
            key: ("راجع الأصل" if not line.get(key) or line["warning"] else "مقترح")
            for key in ("code", "name", "qty", "cost", "total")
        }
    if rows:
        try:
            expected = round(
                sum(r["total"] for r in rows)
                - float(data.get("discount") or 0)
                + float(data.get("tax") or 0),
                2,
            )
            different = abs(float(data.get("total") or 0) - expected) > 0.005
        except ValueError:
            different = True
        if different:
            data["incomplete"] = True
            data["issues"].append(
                "مجموع السطور لا يطابق إجمالي الورقة. راجع البنود الناقصة والضريبة والخصم."
            )
            data["unverified"] = {"total": data["total"]}
            data["total"] = ""
    if not rows:
        data["issues"].append("مقدرتش أحدد الأعمدة. جرّب مراجعة الرؤية أو إدخال يدوي.")
    if not data["supplier"]:
        data["issues"].append("راجع اسم المورد.")
    if not data["total"]:
        data["issues"].append("اكتب إجمالي الورقة للتأكد.")
    if min(img.size) < 480 or ImageStat.Stat(img).stddev[0] < 15:
        data["issues"].append("راجع الإضاءة ودقة الأرقام.")
    data["timing"] = dict(
        enhance=round(start - t, 3),
        ocr=round(recognized - start, 3),
        parse=round(time.perf_counter() - recognized, 3),
    )
    return data
