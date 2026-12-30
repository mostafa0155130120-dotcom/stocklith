"""Publisher tool. Never include private keys or this tool in end-user media."""

import argparse, sys, os, base64, json, datetime, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "runtime/extra"))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

p = argparse.ArgumentParser()
p.add_argument("folder", type=Path)
p.add_argument("--machine")
p.add_argument("--customer")
p.add_argument("--days", type=int, default=0)
args = p.parse_args()
args.folder.mkdir(parents=True, exist_ok=True)
path = args.folder / "issuer.key"
if not path.exists():
    if (args.folder / "issuer.pub").exists():
        raise SystemExit("Restore original key")
    with path.open("xb") as f:
        f.write(Ed25519PrivateKey.generate().private_bytes_raw())
key = Ed25519PrivateKey.from_private_bytes(path.read_bytes())
(args.folder / "issuer.pub").write_bytes(key.public_key().public_bytes_raw())
if args.machine:
    if not args.customer or not re.fullmatch("[0-9A-F]{24}", args.machine) or args.days < 0:
        raise SystemExit("Check customer, machine and days")
    body = dict(
        product="malek-v1",
        customer=args.customer,
        machine=args.machine,
        until=(datetime.date.today() + datetime.timedelta(days=args.days)).isoformat()
        if args.days
        else "",
    )
    data = json.dumps(body).encode()
    token = dict(
        data=base64.b64encode(data).decode(), signature=base64.b64encode(key.sign(data)).decode()
    )
    target = args.folder / (args.machine + ".json")
    target.write_text(json.dumps(token), "utf8")
    print(target)
