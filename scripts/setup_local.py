"""Provision a fresh, isolated developer stage; never touch a shop installation."""

from argparse import ArgumentParser
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd=ROOT):
    subprocess.run([str(arg) for arg in args], cwd=cwd, check=True)


def download(url, path):
    if path.exists():
        return
    temporary = path.with_suffix(".partial")
    run("curl.exe", "-fsSL", "--retry", "3", url, "-o", temporary)
    temporary.replace(path)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="dist-dev")
    args = parser.parse_args()
    stage = (ROOT / args.output).resolve()
    if not stage.is_relative_to(ROOT) or stage == ROOT or stage.exists():
        raise SystemExit("Choose a new staging directory inside the checkout.")
    if stage.name in {
        "backend",
        "frontend",
        "packaging",
        "tests",
        "docs",
        "scripts",
        "data",
        "runtime",
    }:
        raise SystemExit("Choose a dedicated staging directory.")
    runtime = stage / "runtime"
    ai = runtime / "ai"
    ai.mkdir(parents=True)
    run(
        sys.executable,
        "-m",
        "pip",
        "install",
        "--target",
        runtime / "main",
        "fastapi",
        "uvicorn",
        "psycopg[binary]",
        "openpyxl",
        "rapidfuzz",
        "numpy",
        "pillow",
        "onnxruntime",
        "tokenizers==1.0.1",
    )
    run(
        sys.executable,
        "-m",
        "pip",
        "install",
        "--target",
        runtime / "lib",
        "pypdfium2",
        "cryptography",
        "websockets",
    )
    run("npm.cmd", "ci")
    run(
        "npm.cmd",
        "install",
        "--prefix",
        runtime / "vision",
        "tesseract.js@7",
        "@tesseract.js-data/eng",
        "@tesseract.js-data/ara",
    )
    languages = runtime / "languages"
    languages.mkdir()
    for lang in ("eng", "ara"):
        source = (
            runtime
            / "vision/node_modules/@tesseract.js-data"
            / lang
            / "4.0.0_best_int"
            / f"{lang}.traineddata.gz"
        )
        shutil.copy2(source, languages / source.name)
    shutil.copytree(ROOT / "node_modules/@embedded-postgres/windows-x64/native", runtime / "native")
    node = shutil.which("node.exe")
    if not node:
        raise RuntimeError("Node.js is required")
    shutil.copy2(node, runtime / "node.exe")
    prefix = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/"
    for name, path in {
        "e5.onnx": "onnx/model_quantized.onnx",
        "tokenizer.json": "tokenizer.json",
    }.items():
        download(prefix + path, ai / name)
    run(sys.executable, ROOT / "scripts/build.py", stage)
    print(f"Developer staging ready: {stage}. Run server.py --test inside it.")


if __name__ == "__main__":
    main()
