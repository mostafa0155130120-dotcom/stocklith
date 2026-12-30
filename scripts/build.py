"""Assemble a development tree with the same flat paths as installed V3."""

from pathlib import Path
import gzip, os, shutil, subprocess, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/windows"))
from release_files import MODULES


def build(out: Path) -> None:
    if (out / "data").exists() or (out / "testdata").exists() or (out / "issuer.pub").exists():
        raise RuntimeError("Choose an empty staging folder, never an installed shop")
    web = out / "web"
    web.mkdir(parents=True, exist_ok=True)
    for source in MODULES:
        shutil.copy2(ROOT / "backend" / source, out / Path(source).name)
    shutil.copy2(ROOT / "packaging/windows/Start.cmd", out)
    if not (out / "catalog.gz").exists():
        (out / "catalog.gz").write_bytes(gzip.compress(b"[]"))
    front = ROOT / "frontend"
    for f in ("manifest.webmanifest", "icon.svg"):
        shutil.copy2(front / "public" / f, web / f)
    html = (front / "public/index.html").read_text("utf8")
    css = (front / "src/styles/app.css").read_text("utf8")
    if html.count("/* APP_CSS */") != 1:
        raise ValueError("Missing CSS insertion point")
    (web / "index.html").write_text(html.replace("/* APP_CSS */", css), "utf8")
    for f in ("field.html", "field-sw.js"):
        shutil.copy2(front / "field" / f, web / f)
    (web / "field.js").write_text(
        '"use strict";\n'
        + "\n".join(
            (front / "field" / f).read_text("utf8") for f in ("printedDraft.js", "field.js")
        ),
        "utf8",
    )
    modules = ROOT / "node_modules"
    for weight in (400, 500, 700, 800):
        shutil.copy2(
            modules / f"@fontsource/tajawal/files/tajawal-arabic-{weight}-normal.woff2",
            web / f"{weight}.woff2",
        )
    for source, label in {
        "@fontsource/tajawal": "tajawal",
        "react": "react",
        "react-dom": "react-dom",
        "qrcode.react": "qr",
        "lucide-react": "lucide-react",
    }.items():
        shutil.copy2(modules / source / "LICENSE", web / f"{label}-license.txt")
    exe = modules / ".bin" / ("esbuild.cmd" if os.name == "nt" else "esbuild")
    subprocess.run(
        [
            str(exe),
            str(front / "src/App.jsx"),
            "--bundle",
            "--minify",
            "--outfile=" + str(web / "app.js"),
        ],
        check=True,
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "dist")
