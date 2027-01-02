<div align="center">

<img src="frontend/public/icon.svg" alt="Stocklith" width="88" />

# Stocklith

**Offline-first inventory management and AI assistance for auto-parts shops.**

نظام محلي لإدارة مخزون قطع الغيار والمبيعات والفواتير باللغة العربية.

![Windows](https://img.shields.io/badge/Windows-x64-0078D4?style=flat-square&logo=windows)
![Offline](https://img.shields.io/badge/Offline-first-08786E?style=flat-square)
![Arabic](https://img.shields.io/badge/Arabic-RTL-08786E?style=flat-square)
![Status](https://img.shields.io/badge/Status-Development%20Preview-D97706?style=flat-square)

[Features](#features) · [Workflow](#workflow) · [Architecture](#architecture) · [Development](docs/DEVELOPMENT.md) · [Web preview and sync lab](docs/HYBRID.md)

</div>

## What is Stocklith?

Stocklith gives spare-parts shops one Arabic workspace to import their catalogue, find compatible parts, compare prices, review supplier invoices and record daily transactions without a mandatory internet connection. Each installation has its own shop identity, local database, owner and employee accounts.

> **"عندك فانوس تويوتا خلفي؟ طب الياباني بكام؟"**
> The assistant retrieves recorded inventory facts and follows the conversation context. Stock changes require explicit confirmation.

## Features

| | Capability |
|:--:|---|
| 🔎 | **Catalogue:** search names, codes, vehicles, years and origin; compare availability and prices. |
| 🤖 | **Local AI:** Egyptian Arabic queries, follow-ups, stock totals and proposed actions grounded in the shop's data. |
| 🧾 | **Supplier invoices:** image/PDF reading, catalogue matching, numeric review and confirmation before stock changes. |
| 🛒 | **Daily operations:** sales, purchases, linked returns, stock counts, pricing and movement history. |
| 📱 | **Mobile journal:** paired devices, encrypted offline drafts, queued movements and local-network sync. |
| 📊 | **Data management:** spreadsheet import/export, quality review, shortage tracking and confirmed alternatives. |
| 🔐 | **Shop control:** mandatory owner setup, employee roles, isolated installations, session/device revocation and sealed backups and owner-controlled encrypted recovery. |
| 🛠️ | **Distribution:** Windows staging and signed application-file updates with tested file rollback. |

## Workflow

```mermaid
flowchart LR
    A["Set up shop<br/>and import catalogue"] --> B["Find parts<br/>or ask AI"]
    B --> C["Sale, purchase<br/>or invoice review"]
    M["Mobile journal<br/>offline"] -->|LAN sync| C
    C --> D["Confirm transaction"]
    D --> E["Update stock<br/>and audit history"]
```

## Architecture

A local modular monolith with independently organized AI, inventory, invoices, security and database modules. Each installation has a separate data root and shop identity. The language model cannot directly write inventory.

```mermaid
flowchart TB
    D["Desktop · React"] --> API["FastAPI · Authentication / Roles"]
    M["Mobile · PWA / IndexedDB"] -->|Paired LAN sync| API
    API --> I["Inventory / Orders"]
    API --> A["AI / Retrieval"]
    API --> O["Invoice review / OCR"]
    I --> DB[("Shop-scoped PostgreSQL")]
    A --> DB
    A --> L["Local Qwen 3.5 4B · Ollama<br/>Multilingual E5"]
    O --> T["Tesseract OCR"]
    O --> I
```

**Stack:** Python · FastAPI · PostgreSQL · React · Ollama · ONNX · Tesseract · Service Worker

```text
backend/      API, AI, inventory, invoices, security and storage
frontend/     Desktop interface and offline mobile journal
packaging/    Windows installer and signed update tooling
scripts/      Development build
tests/        Unit, integration, browser and benchmark suites
docs/         Architecture, product roadmap and acceptance evidence
```

## Getting started

Development prerequisites: **Windows x64**, **Python 3.14**, **Node.js 22** and Git.

```powershell
npm ci
npm run build
npm run lint
npm run typecheck
npm test
```

See the [developer setup guide](docs/DEVELOPMENT.md) for the complete local runtime and disposable test environments. Never point test suites at shop data.

## Release status

**Development preview for independent review.** Add basket lines with F2, review with F8, print a quotation and confirm a sale. After an interrupted response, look up the committed receipt without repeating the sale. History and Excel use the same filters, original transaction amounts and Cairo dates. [Arabic counter guide](docs/SHOP.md)

The [test report](docs/TESTS.md) separates synthetic browser cases, replayed conversations and retrieval ranks. Physical devices, independent language evaluation, clean Windows installation, migration interruption and installer signing remain release gates. Image capture and OCR are deferred in this round. Earlier failures on unseen invoices remain open.

A sealed backup belongs to one installation and is readable. Owners can export a separate encrypted kit for an unopened installation. Keep the recovery phrase separately. Recreate employees and device trust after recovery. [Recovery scope and limits](docs/DISTRIBUTION.md)

[Architecture](docs/ARCHITECTURE.md) · [Shop guide (Arabic)](docs/SHOP.md) · [Test evidence](docs/TESTS.md) · [Distribution](docs/DISTRIBUTION.md) · [Roadmap](docs/PRODUCT_ROADMAP.md) · [Handoff](docs/HANDOFF.md)
