"""Emit a private test deployment manifest on stdout after npm run build:cloud."""

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def manifest():
    assets = {
        "api/index.py": "from backend.cloud.app import create_app\napp = create_app()\n",
        "vercel.json": json.dumps(
            {
                "functions": {"api/index.py": {"includeFiles": "backend/**"}},
                "rewrites": [
                    {"source": path, "destination": "/api/index"}
                    for path in ("/v1/(.*)", "/ready", "/health")
                ],
                "headers": [
                    {
                        "source": "/(.*)",
                        "headers": [
                            {"key": "X-Robots-Tag", "value": "noindex, nofollow"},
                            {"key": "Cache-Control", "value": "no-store"},
                            {"key": "X-Frame-Options", "value": "DENY"},
                            {"key": "Referrer-Policy", "value": "no-referrer"},
                            {
                                "key": "Content-Security-Policy",
                                "value": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
                            },
                        ],
                    }
                ],
            }
        ),
        "requirements.txt": (root / "backend/cloud/requirements.txt").read_text(),
    }
    for name in ("index.html", "style.css", "workspace.js"):
        assets["public/" + name] = (root / "apps/web" / name).read_text(encoding="utf8")
    for name in (
        "cloud/app",
        "cloud/authority",
        "cloud/domain",
        "cloud/imports",
        "cloud/intelligence",
        "cloud/models",
        "cloud/store",
        "cloud/sync",
        "ai/chat_contract",
        "ai/followups",
        "domain/contracts",
        "inventory/classification",
    ):
        path = "backend/" + name + ".py"
        assets[path] = (root / path).read_text(encoding="utf8")
    return [{"file": path, "data": body} for path, body in assets.items()]


if __name__ == "__main__":
    print(json.dumps(manifest(), ensure_ascii=False))
