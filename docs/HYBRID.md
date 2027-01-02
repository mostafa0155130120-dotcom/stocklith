# Stocklith web and hybrid development preview

التجربة منفصلة عن نسخة المحل. استخدم بيانات وهمية فقط. تشغيل نسخة الويب لا يحتاج تشغيل الكاشير. المزامنة متاحة في بيئة اختبار فارغة فقط. ما تفتحش سيرفر الكاشير على الإنترنت.

## Try a disposable workspace

Use a clean Linux or WSL checkout as a regular user with Python 3.12, Node 22+ and the PostgreSQL 16 server and client tools on PATH. On Debian-based installations the tools may be in /usr/lib/postgresql/16/bin. There is no need to start a system database. The helper creates a new loopback-only cluster, discards inherited application credentials and uses random ports and temporary credentials. It drops the entire **temporary** workspace on exit.

```bash
python3 -m venv /tmp/stocklith-web-venv
source /tmp/stocklith-web-venv/bin/activate
export PATH="/usr/lib/postgresql/16/bin:$PATH"
python -m pip install -r tests/cloud/requirements.txt
npm ci --force --ignore-scripts
npm run build:cloud
python scripts/check_hybrid.py --demo
```

The existing lockfile includes a Windows PostgreSQL binary. On Linux the npm flag above permits installing that dependency. The preview uses the PostgreSQL tools on PATH. Open the printed loopback URL, create a synthetic shop, upload the following UTF-8 CSV and inspect the preview. Type Enter in the terminal when finished. The printed URL only works while this process is running.

```csv
اسم الصنف,كود,الكمية,سعر البيع,الماركة
فلتر زيت,F001,6,129,ياباني
تيل فرامل,B002,3,250,كوري
تيل فرامل,B002,5,255,كوري
```

Expect one ready row and two conflicting rows. Select at most one B002. After confirmation, sell two F001, check the receipt for EGP 258.00 and ask the assistant about فلتر زيت. Four units should remain. Use the team page to add a viewer, who must have no write or cost access. A second signup gets a separate empty shop. Usernames are globally unique in this prototype.

## Reproduce verification

```bash
npm run build
npm test
python -m playwright install chromium
python scripts/check_hybrid.py --browser
```

Set CHROME to an installed Chromium binary to skip the Playwright download. Omit --browser for database and API checks only. The optional image test needs Tesseract with Arabic and English data, Pillow with raqm, and NotoSansArabic-Regular.ttf in the system Noto directory. A skip means OCR remains unverified on that machine. The test evaluates a synthetic heading, one number and the absence of ledger writes. It does not establish line-item accuracy.

For the extended counter and field run on Linux, use a separate temporary npm prefix with the same OCR assets as the Windows stage. Keep ports 18643 and 28979 free. Set CHROME to an absolute Chromium executable. The extra run uses a disposable recovery target and a separate loopback PostgreSQL server. The test maps Linux PostgreSQL tools into the temporary stage and disables Unix sockets. It exercises the recovery code, counter, offline field notebook and integration scripts. It does not execute a Windows installer.

```bash
vision="$(mktemp -d)"
npm install --prefix "$vision" --ignore-scripts --no-audit --no-fund tesseract.js@7 @tesseract.js-data/ara@1 @tesseract.js-data/eng@1
python scripts/check_hybrid.py --browser --counter-vision "$vision"
```

The suite stages legacy modules under a temporary path. It uses real PostgreSQL tables with test doubles for Windows engine startup, licensing and the optional ONNX ranker. It exercises both directions, lost acknowledgements, local writes during snapshot download, restore epoch changes, device revocation, cursor order, stale inventory, transaction rollback, shop and role boundaries, spreadsheet conflicts, 12k and 50k synthetic catalogues. Search p95 is computed from 20 sequential warm TestClient requests. At the end a pg_dump archive is restored into another disposable database. The script compares table counts, content checksums and RLS flags. This drill covers the cloud database only.

## Architecture decisions

1. Keep the signed desktop release path independent. The web frontend in apps/web is React bundled by esbuild. A separate FastAPI factory serves the app and API on the same origin. The Windows installer and its startup path do not include the bridge.
2. Each account belongs to a shop. A request-local transaction resolves its owner, session or device, sets the tenant locally, and uses forced PostgreSQL row policies for the business tables. Authentication and shop metadata use explicit lookups. The app rejects superuser and BYPASSRLS roles. Schema ownership stays with a separate administrator. The QA runtime cannot update or delete recorded events.
3. Commands carry UUIDs and revisions. A shop transaction assigns the event sequence, updates balances, checks per-line prices and persists receipts. The API stores monetary values in integer piastres. Unknown quantity remains distinct from zero. Returns use the original receipt's price. Stock commands require confirmation. The assistant has read-only catalogue tools.
4. Uploads stage CSV or XLSX rows with provenance and per-user previews. Existing products stay unchanged. An approval posts chosen new products in one transaction. Exact name corrections are shop-specific. Use **حفظ المراجعة** to persist selections and edits, then reopen the preview from the same account. Unsaved changes remain in the tab. The revision prevents stale saves and approvals. Filtering preserves original row indices. Conflicting rows and model suggestions require opt-in. A manager can later change a category through **إدارة**. That command records old and new labels and updates the shop-specific exact-name feedback. Parsing is synchronous. Limits are 8 MB, 50,000 rows and 100 columns.
5. Desktop integration is outbound only. Its journal is an outbox. A local installation ID, restore epoch and log ID form a stable command ID. The bridge uses server acknowledgements and refreshes the branch projection from a snapshot on change. Network calls release the counter lock. If new local rows arrive, the snapshot is deferred. A cloud update appears locally as an import. Full historical receipts are not mirrored. The owner sees the last reported cursor, the most recent push conflict count and up to 25 unresolved warnings. Replaying an accepted command clears only a warning with the same shop, device, UUID and payload digest. A conflicting count stays paused for manual reconciliation. Never issue a fresh UUID just to clear a warning. Adjusted purchase invoices pause before submission because the web ledger cannot represent the adjustment. A cursor is a log position, not the number of outstanding edits.

## Configuration outside the disposable runner

For a separate synthetic development database provision an empty stock schema, apply backend/cloud/schema.sql as the migration owner and give the runtime role the same grants as scripts/check_hybrid.py. The bootstrap includes an additive change to imports.review and a tenant-protected sync_conflicts table and the sku_lookup index. For a disposable older cloud workspace, apply schema.sql as the schema owner inside a transaction, verify the new objects and repeat grants including the new table. Before committing, ROLLBACK reverts this change. After commit, retain review data and conflict records if rolling back the application. No customer migration is approved. Never run it on the desktop database. Supply DATABASE_URL and STOCK_ORIGIN as process secrets/configuration. Use the exact browser origin with HTTPS or loopback HTTP. STOCK_SIGNUP defaults closed. Set it to open only in a controlled test. Run the web bundle step before starting the server.

```bash
python -m uvicorn backend.cloud.app:create_app --factory --host 127.0.0.1 --port 8000
```

The optional local router uses STOCK_CATEGORIES_MODEL and STOCK_QUERY_MODEL, falling back to STOCK_MODEL. Supported local Ollama tags are qwen3.5:2b, qwen3.5:4b and qwen3.5:9b at loopback port 11434. A comma-separated list of up to two permitted tags per task tries the second on transport failure or invalid output if time remains in the 12-second retry window. Invalid configurations disable that task's inference. Empty configuration selects deterministic rules. No remote inference fallback exists. Only the first 16 ambiguous rows per upload are candidates for a model suggestion. Model responses are filtered against allowed labels and query text. Extracted fallback hits remain suggestions and cannot populate confirmed chat context. The automated routing test simulates model responses. The separate CPU benchmark measures constrained choices. An end-to-end Ollama evaluation with independent holdouts is required before enabling a model for a shop. The disposable runner deliberately clears model settings.

## Optional model comparison

Use a clean temporary directory and verified local GGUF files. The script has only fixed synthetic inputs, makes no model API calls and does not load application settings. It scores 12 category, 12 Egyptian intent and 12 catalogue choices. Each case offers six answers, with one constrained output token. Timing covers prompt evaluation and generation after tokenization and excludes model loading. The small sample makes p95 the maximum. See [the handoff](HANDOFF.md) for the observed scores and limitations.

```bash
lab="$(mktemp -d)"
npm install --prefix "$lab" --ignore-scripts --no-audit --no-fund node-llama-cpp@3.22.5 @node-llama-cpp/linux-x64@3.22.5
cp scripts/benchmark_hybrid.mjs "$lab/"
node "$lab/benchmark_hybrid.mjs" /absolute/path/to/verified-model.gguf
```

## Windows integration lab

Use a new synthetic workspace. In the owner team view create a device for one branch. Store the displayed pairing JSON privately outside the repository, restrict its file permissions, and revoke it after the trial. The token confers administrative access for that branch and can affect shared catalogue prices. Never paste it in logs or tickets. Run from a separate Windows development checkout with the cloud dependencies installed and a local test service on the specified origin.

```powershell
python scripts/setup_local.py --output dist-lab-edge
python scripts/hybrid_lab.py --stage dist-lab-edge --url http://127.0.0.1:8000 --pair "$HOME\stocklith-lab-pair.json"
```

The runner requires an empty test stage on first use. It checks pairing before startup. Unsupported local edits, unmapped products, stale versions, restore changes and receipt mismatches pause replication. Preserve both journals for reconciliation. Do not remove the guards or point the runner at an existing shop. The Windows runner still needs a clean physical-machine test.

## Release gates still open

- Expand shared domain coverage and contract tests. Rehearse a read-only inventory migration including IDs, nulls and historical receipts on an authorized copy. Prove rollback before a pilot.
- Implement durable conflict resolution, richer partial replay, disconnected allocation policies, versioned migrations and background imports. Verify hard crashes, real LAN and offline restart behavior.
- Complete the private model evaluation on held-out Arabic, English and Franco queries. Review OCR with real authorized invoices, fitment and variant matching. Validate voice, barcode, printer and camera on actual hardware.
- Check record retention, identity recovery and invitations, distributed abuse limits, security review and full release CI. Validate reorder and anomaly metrics on historical periods before enabling advanced forecasting.
- Test signed Windows installation, backup restoration and updates. Obtain owner approval before merge, deployment, transferring real data or running a pilot. There is no paid API, external hosting or production SLA in this preview.
