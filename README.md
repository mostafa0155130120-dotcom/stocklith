<div align="center">

<img src="frontend/public/icon.svg" alt="Stocklith" width="88" />

# Stocklith

**AI-powered, offline-first inventory management for auto-parts shops.**

نظام ذكي لإدارة محلات قطع الغيار: ابحث، بيع، سجل فواتيرك وتابع المخزون من الكمبيوتر والموبايل.

![Windows](https://img.shields.io/badge/Windows-x64-0078D4?style=flat-square&logo=windows)
![Offline](https://img.shields.io/badge/Offline-first-08786E?style=flat-square)
![Arabic](https://img.shields.io/badge/Arabic-RTL-08786E?style=flat-square)
![Status](https://img.shields.io/badge/Status-Development%20Preview-D97706?style=flat-square)

[Features](#features) · [How it works](#how-it-works) · [Architecture](#architecture) · [Developer setup](docs/DEVELOPMENT.md)

</div>

## What is Stocklith?

Stocklith replaces scattered spreadsheets and manual stock checks with one Arabic workspace built for the daily needs of an Egyptian spare-parts shop. The owner can find a part by name or code, ask the AI about stock and prices, review supplier invoices, and manage daily sales — without depending on the internet.

> **“عندك فانوس خلفي هايس 2010؟ طب الياباني بكام؟”**  
> The built-in AI assistant searches the shop's catalogue and retrieves recorded options, prices and availability. Stock changes require explicit confirmation.

## Features

| | Feature | What it does |
|:--:|---|---|
| 🔎 | **Smart catalogue search** | Find parts by name, code, vehicle, year and origin. |
| 🤖 | **AI assistant** | Ask in Egyptian Arabic, compare options, and review proposed stock actions. |
| 🧾 | **Invoice OCR** | Read supplier images and PDFs, match items, and review quantities and prices before approval. |
| 🛒 | **Shop operations** | Record sales, purchases, returns, stock counts and price changes. |
| 📱 | **Offline mobile journal** | Save drafts and queue movements away from the shop; sync over a trusted local network. |
| 📊 | **Inventory & reporting** | Track shortages, confirmed alternatives and movement history; import or export spreadsheets. |
| 🔐 | **Local data control** | Employee roles, device pairing, backups and signed update tooling. |

## How it works

```mermaid
flowchart LR
    A["Import catalogue<br/>Excel / CSV"] --> B["Search parts<br/>or ask the AI"]
    B --> C["Sale, purchase<br/>or invoice review"]
    C --> D["Confirm transaction"]
    D --> E["Update stock<br/>and audit history"]
    M["Mobile journal<br/>offline"] -->|LAN sync| D
```

## Architecture

One local **modular monolith** — shop operations remain independent of the language model. The AI retrieves catalogued facts; validated transaction services control changes to inventory.

```mermaid
flowchart TB
    subgraph Clients["User interfaces"]
        D["Windows · React"]
        M["Mobile · IndexedDB / PWA"]
    end
    D --> API["FastAPI · Local API"]
    M -->|LAN sync| API
    subgraph Core["Backend modules"]
        API --> I["Inventory / Orders"]
        API --> A["AI / Retrieval"]
        API --> O["Invoice review / OCR"]
    end
    I --> DB[("PostgreSQL<br/>Local database")]
    A --> DB
    A --> L["Qwen 3.5 4B · Ollama<br/>Multilingual E5"]
    O --> T["Tesseract OCR"]
    O --> I
```

**Tech stack:** Python · FastAPI · PostgreSQL · React · Ollama / Qwen · ONNX · Tesseract · Service Worker

## Project structure

```text
backend/      API, AI, inventory, invoices, security and storage
frontend/     React UI and offline mobile journal
packaging/    Windows installer, updater and publisher utilities
scripts/      Development setup and build
tests/        Unit, integration, browser and benchmark tests
docs/         Guides, test evidence and development handoff
```

## Getting started

Development prerequisites: **Windows x64**, **Python 3.14**, **Node.js 22** and Git.

```powershell
npm ci
npm run build
npm test
```

Build output is staged in `dist/`. For a complete local runtime, follow the [developer setup guide](docs/DEVELOPMENT.md). Never run development or integration tests against a shop's database.

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [Shop guide (Arabic)](docs/SHOP.md) · [Testing](docs/TESTS.md) · [Distribution](docs/DISTRIBUTION.md) · [Development handoff](docs/HANDOFF.md)

> **Development preview:** real supplier invoice accuracy, physical Android/iOS testing, clean Windows installation and licensing/security checks remain release gates. Shop records, credentials, model weights and signing keys are not included in this repository.
