"""Standalone synthetic update lab. Never execute in an installed directory."""

import os, sys
from pathlib import Path

if not (
    Path.cwd().name.startswith("update-")
    and not any(
        Path(x).exists() for x in ["data", "testdata", "issuer.pub", "Malek.exe", "opening.gz"]
    )
):
    raise SystemExit("Use a fresh update-* lab containing dist files and runtime only")
sys.path.insert(0, os.environ["UPDATE_TOOLS"])
import update as up
from tempfile import TemporaryDirectory
from cryptography.exceptions import InvalidSignature
from zipfile import ZipFile

with TemporaryDirectory() as tmp:
    key = up.Ed25519PrivateKey.generate()
    private = Path(tmp) / "temp.key"
    private.write_bytes(key.private_bytes_raw())
    Path("issuer.pub").write_bytes(key.public_key().public_bytes_raw())
    archive = Path(tmp) / "bundle.zip"
    up.build(archive, private)
    files = up.verify(archive)
    assert b"DEVELOPMENT = False" in files["offline.py"]
    assert set(files) == {f.as_posix() for f in Path("web").iterdir()} | {
        f.name for f in Path(".").glob("*.py")
    } | {"ocr.cjs"}
    bad = Path(tmp) / "invalid.zip"
    with ZipFile(bad, "w") as z, ZipFile(archive) as source:
        for k in source.namelist():
            z.writestr(k, b"changed" if k == "web/app.js" else source.read(k))
    try:
        up.verify(bad)
    except InvalidSignature:
        pass
    else:
        raise AssertionError()
    Path("data").mkdir()
    sentinel = Path("data/sentinel")
    sentinel.write_text("old")
    Path("web/index.html").write_text("baseline")
    up.apply(files)
    sentinel.write_text("new")
    assert Path("web/index.html").read_bytes() == files["web/index.html"]
    up.restore(up.previous)
    assert Path("web/index.html").read_text() == "baseline" and sentinel.read_text() == "new"
    up.write(up.marker, up.previous.read_bytes())
    Path("web/index.html").write_text("partial")
    up.restore(up.marker)
    assert (
        not up.marker.exists()
        and Path("web/index.html").read_text() == "baseline"
        and sentinel.read_text() == "new"
    )
    print(
        "PASS signed files, altered asset rejection, apply, rollback, pending recovery with post-update data preserved"
    )
