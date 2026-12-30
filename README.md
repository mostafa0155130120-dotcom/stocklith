# Malek AI | ملك الياباني

**Offline-first inventory and AI assistant for Egyptian auto-parts shops.**

Malek brings catalogue search, daily shop transactions and supplier invoice review into a single Arabic workspace. It runs locally on Windows and keeps shop data on the owner's device.

> Development candidate — not approved for commercial deployment. Real supplier invoices, physical Android/iOS devices and independent installer/security validation remain release gates.

## Features

- **Inventory:** search by name, part code, vehicle, year and origin; track stock, prices, confirmed alternatives and shortages.
- **Malek assistant:** Egyptian Arabic queries, contextual catalogue retrieval, price/stock comparisons and confirmed transactional actions.
- **Invoices and sales:** supplier image/PDF review, purchases, quick sales, returns, stock counts, price changes and audit exports.
- **Mobile field journal:** local pairing, offline drafts and queued movements with conflict-aware LAN synchronisation.
- **Data control:** Excel/CSV import and export, roles, backup/restore and signed update tooling.

## Architecture

```mermaid
flowchart LR
    Desktop["Windows desktop / React"] --> API["Local FastAPI"]
    Phone["Mobile offline journal"] -->|Trusted LAN sync| API
    API --> Inventory["Inventory & transactions"]
    API --> Assistant["Catalogue retrieval & Malek"]
    API --> Invoice["Invoice review & OCR"]
    Inventory --> DB[("Local PostgreSQL")]
    Assistant --> DB
    Assistant --> Model["Qwen 3.5 4B / Ollama"]
    Invoice --> OCR["Tesseract OCR"]
    Invoice --> Inventory
```

**Stack:** Python · FastAPI · PostgreSQL · React · esbuild · Ollama/Qwen · ONNX multilingual retrieval · Tesseract · IndexedDB/Service Worker · Windows installer.

## Repository

```text
backend/      API, AI, inventory, invoices, storage and security
frontend/     React application, mobile journal and static assets
packaging/    Windows installer, updater and publisher tooling
scripts/      Development setup and build orchestration
tests/        Unit, integration, browser and benchmark checks
docs/         Architecture, shop guide, testing and release handoff
```

## Getting started

Windows x64, Python 3.14, Node.js 22 and Git are the development baseline.

```powershell
npm ci
npm run build
npm test
```

This assembles a **source-only staging build** in `dist/`; it does not install or modify a shop. See the [developer guide](docs/DEVELOPMENT.md) for local runtime provisioning, database isolation and the complete launch procedure.

## Documentation

[Developer setup](docs/DEVELOPMENT.md) · [Architecture](docs/ARCHITECTURE.md) · [Shop guide (Arabic)](docs/SHOP.md) · [Testing](docs/TESTS.md) · [Release & distribution](docs/DISTRIBUTION.md) · [Current handoff](docs/HANDOFF.md)

Shop data, credentials, model weights, signing material and executable bundles are intentionally excluded from this private source repository. Distribution and third-party licence review remain pending.
