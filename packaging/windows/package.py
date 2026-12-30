from pathlib import Path
from release_files import FILES, customer_code
import gzip, json, zipfile, hashlib, struct, shutil, sys, os

work = Path(sys.argv[1])
d = Path(sys.argv[2])
public = work / "private-issuer/issuer.pub"
assert public.is_file() and public.stat().st_size == 32
notices = work / "notices"
target = d.parent / "MalekAI-V33-Setup.exe"
stub = d.parent / "installer.exe"
shutil.copyfile(stub, target)
offset = stub.stat().st_size
with zipfile.ZipFile(
    target, "a", compression=zipfile.ZIP_DEFLATED, compresslevel=2, allowZip64=True
) as z:
    for p in d.rglob("*"):
        rel = p.relative_to(d)
        if (
            not p.is_file()
            or "__pycache__" in rel.parts
            or p.suffix in (".pyc", ".log", ".key", ".npz", ".wav", ".pdb", ".xlsx")
        ):
            continue
        if p.suffix == ".zip" and rel.as_posix() != "runtime/python/python314.zip":
            continue
        if rel.parts[0] not in ("runtime", "web") and rel.as_posix() not in (
            *FILES,
            "Start.cmd",
            "Malek.exe",
        ):
            continue
        if (
            rel.parts[0] == "runtime"
            and "models" in rel.parts
            and not ("blobs" in rel.parts or p.name == "4b")
        ):
            continue
        if rel.parts[0] == "web" and p.suffix not in (
            ".woff2",
            ".svg",
            ".js",
            ".html",
            ".txt",
            ".webmanifest",
        ):
            continue
        if rel.parts[:2] == ("runtime", "ai") and p.name not in ("e5.onnx", "tokenizer.json"):
            continue
        if (
            rel.parts[0] == "web"
            and not p.name.endswith("-license.txt")
            and p.name
            not in (
                "400.woff2",
                "500.woff2",
                "700.woff2",
                "800.woff2",
                "app.js",
                "field.js",
                "field-sw.js",
                "field.html",
                "manifest.webmanifest",
                "icon.svg",
                "index.html",
            )
        ):
            continue
        if p.name == "offline.py":
            code = customer_code(p.read_text("utf8"))
            z.writestr("offline.py", code)
        else:
            z.write(
                p,
                rel.as_posix(),
                compress_type=zipfile.ZIP_STORED
                if p.stat().st_size > 150000000
                else zipfile.ZIP_DEFLATED,
            )
    for p in notices.glob("*"):
        if p.name.lower().startswith(("@zxing", "clip", "whisper", "silero")):
            continue
        if p.suffix in (".txt", ".zip"):
            z.write(p, "NOTICES/" + p.name)
    z.writestr("catalog.gz", gzip.compress(b"[]"))
    z.write(public, "issuer.pub")
    z.writestr(
        "START-HERE.txt",
        "ملفات البداية فاضية. شغّل Malek.exe وابعث كود الجهاز للموزع للحصول على ملف التفعيل. افتح البرنامج من اختصار ملك ٣. راجع تراخيص الطرف الثالث في NOTICES. مكتبات Psycopg متاحة وفق LGPL-3.0 وقابلة للاستبدال داخل runtime/main. لا يُمنع تعديل هذه المكتبات أو فحصها لتصحيح التعديلات.",
    )
    assert not any(
        k.startswith(("data/", "testdata/", "opening.gz", "issuer.key")) or "initial.npz" in k
        for k in z.namelist()
    )
    for required in (
        *FILES,
        "web/400.woff2",
        "web/500.woff2",
        "web/700.woff2",
        "web/800.woff2",
        "web/react-license.txt",
        "web/react-dom-license.txt",
        "web/tajawal-license.txt",
        "web/lucide-react-license.txt",
        "web/qr-license.txt",
        "catalog_search.py",
        "validation.py",
        "invoice_reader.py",
        "ocr.cjs",
        "runtime/python/python314.zip",
        "runtime/python/python.exe",
        "runtime/ai/e5.onnx",
        "web/field.html",
        "inventory.py",
        "runtime/engine/ollama.exe",
        "web/app.js",
        "issuer.pub",
        "runtime/native/bin/pg_ctl.exe",
    ):
        assert required in z.namelist(), required
    print("Customer entries:", len(z.namelist()), flush=True)
with target.open("rb") as f:
    f.seek(offset)
    h = hashlib.file_digest(f, "sha256").digest()
with target.open("ab") as f:
    f.write(struct.pack("<q", offset) + h)
print("Customer setup size", target.stat().st_size, flush=True)
