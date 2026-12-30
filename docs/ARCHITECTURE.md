# Architecture

The checkout is layered by responsibility; the installed application intentionally retains a flat runtime layout to preserve compatibility with V3. Do not import the source folders as if they were an installation.

| Source | Responsibility |
| --- | --- |
| `backend/server.py`, `backend/api/` | Application startup, local API and route registration |
| `backend/ai/` | Dialogue context, catalogue search, constraints and local model fallback |
| `backend/inventory/` | Catalogue classification, stock and order workflows |
| `backend/invoices/` | Document parsing, OCR and invoice matching |
| `backend/domain/`, `backend/storage/` | Contracts and local storage |
| `backend/security/` | Credentials, entitlement, LAN pairing and validation |
| `frontend/src/` | React screens, reusable components, API services and styles |
| `frontend/field/` | Offline field journal and service worker |
| `packaging/windows/` | Staging asset manifest, installer and signed updater |
| `packaging/publisher/` | Separate publisher tools; never ship private signing material |
| `tests/` | Synthetic unit checks, integration fixtures, browser and benchmark scripts |

## Data and transaction boundaries

The browser sends an explicit preview, then a confirmation to the local API. The server validates inputs, confirmed identity, revisions, role and transaction constraints before changing the database. Stock, audit entries, and purchase records are journalled locally. Search and chat should never invent price, quantity or compatibility. OCR produces reviewable evidence, not automatic additions.

The phone's IndexedDB journal and cached interface can operate without network after initial setup. Pairing and later synchronisation require a trusted local connection. A conflict must be reviewed, not overwritten. The current text reader is not a substitute for validated invoice recognition.

## Build boundary

`scripts/build.py` maps backend modules using the explicit `packaging/windows/release_files.py` manifest, bundles the React app and assembles field assets and fonts. This is separate from runtime setup and customer packaging. The flat staging output keeps existing runtime/data relative paths and preserves the installed layout; never point a builder or test at a customer installation.

Private signing material, database files, browser state, customer invoices, real catalogues and large model weights are not source assets. Customer packaging must exclude all such data and distinguish publisher-only tools.
