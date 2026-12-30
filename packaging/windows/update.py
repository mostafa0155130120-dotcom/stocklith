"""Run trusted updater with installed Python, working directory = V3 app."""

import sys, os, subprocess, zipfile, socket, datetime, hashlib, json, shutil
from pathlib import Path

root = Path.cwd()
sys.path[:0] = [str(root / "runtime" / n) for n in ("main", "lib", "extra")]
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_files import FILES as names, customer_code


def manifest(files):
    return (
        b"Malek-update-V3-to-3.3\0"
        + json.dumps(
            {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}, sort_keys=True
        ).encode()
    )


def build(dest, key):
    files = {n: Path(n).read_bytes() for n in names}
    files["offline.py"] = customer_code(files["offline.py"].decode()).encode()
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
        z.writestr(
            "signature",
            Ed25519PrivateKey.from_private_bytes(Path(key).read_bytes()).sign(manifest(files)),
        )


def verify(path):
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) != len(names) + 1 or sum(i.file_size for i in z.infolist()) > 15000000:
            raise ValueError("size")
        files = {k: z.read(k) for k in names}
        Ed25519PublicKey.from_public_bytes(Path("issuer.pub").read_bytes()).verify(
            z.read("signature"), manifest(files)
        )
        for k, v in files.items():
            if k.endswith(".py"):
                compile(v, k, "exec")
        return files


def write(k, v):
    p = Path(k)
    tmp = p.with_suffix(".updating")
    with tmp.open("wb") as f:
        f.write(v)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(p)


backup = root / "recovery"
marker = backup / "pending"
previous = backup / "previous"


def rollback_inventory(directory):
    return {
        k: hashlib.sha256((directory / k).read_bytes()).hexdigest()
        for k in (*names, "missing")
        if (directory / k).is_file()
    }


def restore(record):
    d = (backup / record.read_text()).resolve()
    if d.parent != backup or not (d / "missing").is_file():
        raise ValueError("backup")
    manifest_path = d / "rollback.json"
    if not manifest_path.is_file() or json.loads(manifest_path.read_bytes()) != rollback_inventory(
        d
    ):
        raise ValueError("Damaged rollback files or earlier updater required")
    missing = (d / "missing").read_text().split()
    # Preflight the whole recovery set before replacing the first file.
    if not set(missing).issubset(names) or any(
        not (d / k).is_file() for k in names if k not in missing
    ):
        raise ValueError("Incomplete backup or incompatible updater version")
    for k in names:
        if k in missing:
            Path(k).unlink(missing_ok=True)
        else:
            write(k, (d / k).read_bytes())
    marker.unlink(missing_ok=True)


def apply(files):
    if marker.exists() or Path("data/pg/postmaster.pid").exists():
        raise RuntimeError("Pending update or open data directory")
    d = backup / datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    (d / "web").mkdir(parents=True)
    for k in names:
        if Path(k).exists():
            shutil.copy2(k, d / k)
    (d / "missing").write_text(" ".join(k for k in names if not Path(k).exists()))
    write(d / "rollback.json", json.dumps(rollback_inventory(d)).encode())
    if Path("data").exists():
        shutil.copytree("data", d / "data")
    if any((d / k).read_bytes() != Path(k).read_bytes() for k in names if Path(k).exists()):
        raise IOError("Incomplete program backup")
    write(marker, d.name.encode())
    try:
        for k, v in files.items():
            write(k, v)
        if any(Path(k).read_bytes() != v for k, v in files.items()):
            raise IOError("mismatch")
        subprocess.run(
            [str(root / "runtime/python/python.exe"), "-X", "utf8", "-c", "import server"],
            check=True,
        )
        write(previous, d.name.encode())
        marker.unlink()
    except BaseException:
        restore(marker)
        raise


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "build":
        build(*sys.argv[2:])
    elif action == "verify":
        verify(sys.argv[2])
    else:
        if not Path("Malek.exe").is_file() or Path("data/pg/postmaster.pid").exists():
            raise RuntimeError("Close V3 and stop its PostgreSQL cleanly first")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 18651))
            if marker.exists():
                restore(marker)
                print("Recovered interrupted update. Retry manually.")
            elif action == "rollback":
                restore(previous)
            elif action == "apply":
                apply(verify(sys.argv[2]))
            else:
                raise ValueError(action)
    print("OK", action)
