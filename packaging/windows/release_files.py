"""Explicit list of source assets shared by staging, installer and signed update."""

from pathlib import Path

MODULES = (
    "server.py",
    "storage/postgres_store.py",
    "api/invoice_api.py",
    "inventory/inventory.py",
    "inventory/catalogue.py",
    "inventory/classification.py",
    "inventory/orders.py",
    "inventory/ledger.py",
    "inventory/supply.py",
    "ai/catalog_search.py",
    "ai/matching.py",
    "ai/assistant.py",
    "ai/chat_contract.py",
    "ai/conversation.py",
    "ai/retrieval.py",
    "ai/followups.py",
    "security/validation.py",
    "security/recovery.py",
    "security/mobile.py",
    "security/offline.py",
    "invoices/ocr.cjs",
    "invoices/invoice_reader.py",
    "invoices/paper.py",
    "domain/contracts.py",
)
FILES = tuple(Path(p).name for p in MODULES) + (
    "web/index.html",
    "web/app.js",
    "web/field.js",
    "web/field-sw.js",
    "web/field.html",
    "web/icon.svg",
    "web/manifest.webmanifest",
    *(f"web/{weight}.woff2" for weight in (400, 500, 700, 800)),
    *(
        f"web/{package}-license.txt"
        for package in ("tajawal", "lucide-react", "qr", "react", "react-dom")
    ),
)
if len(FILES) != len(set(FILES)):
    raise ValueError("Duplicate installed filename")


def customer_code(source: str) -> str:
    marker = "DEVELOPMENT = True"
    if source.count(marker) != 1:
        raise ValueError("Missing development flag")
    return source.replace(marker, "DEVELOPMENT = False")
