# Stocklith — shop lifecycle, identity, isolation & operational acceptance plan

**Owner requirement, 30 December 2026.** This is an additional implementation and acceptance checklist for Codex, not a claim that the features below already work. Retain the existing V3.3 QA backlog, especially Egyptian Arabic understanding, Arabic invoice recognition, mobile accuracy/speed, search and transactions. The product is Stocklith; a shop's identity, stock and configuration are its own. No mandatory internet, paid API, remote database, or real-shop modifications during development.

## 1. Architecture and non-negotiable invariants

- Prefer a local modular monolith with an independent data root and database per shop/install. A secure, single-shop installation is the simplest initial commercial boundary. If multiple shops are supported on one Windows computer, use distinct profiles, database namespaces/credentials, storage directories and local ports/instances; make this an explicit choice during onboarding. Never merely filter a shared database in the browser. If choosing a shared database, every query/transaction must enforce immutable shop identity at the backend and be independently tested. Do not introduce cloud multi-tenancy solely to solve this.
- Assign non-reusable shop, account and device IDs; display names and invoice codes are not identities. Resolve the active shop from the authenticated principal and approved device, never trust a shop ID supplied by a client.
- Scope catalogue IDs, transactions, chats/context and pending confirmation tokens, search indexes, alias mappings, image inbox, drafts, export files, audit records, device journals, backup manifests and encryption/signing material to the same shop. Prevent cross-shop leakage in process memory, cache, browser storage, reports and search results.
- Login is required after secure first-run onboarding. Roles are checked at API boundaries, not merely hidden buttons. Authentication, device pairing and authorization are distinct. A password, activation token, shop display name or QR alone must not grant access to another shop.
- Preserve the original shop's existing database, activation and installed directory compatibility. Do not globally replace legacy technical IDs such as `malek-v1`, `MalekInventoryV3`, backup schema or storage keys for cosmetic rebranding. Keep data migrations staged, versioned, validated and rollback-capable. Brand changes must not invalidate licenses or lose files. Do not disclose shop confidential data in GitHub or logs.

## 2. First-run, login, store identity and accounts

| Action | Required behavior and acceptance |
| --- | --- |
| Fresh install | Stocklith branding; no original customer's data, password, historical chats, images, taxonomy or paired devices. Create a shop ID and manager credential in a secure setup step; empty or demo catalogue only by explicit selection. |
| Enter shop details | Shop name/logo/address/contact optional; validate inputs and images. Display the chosen profile in the authenticated workspace, exports and internal invoices. Stocklith remains the product brand. |
| New shop/client | Separate DB/data root, credentials, owner and pairing keys. Existing stores remain byte-for-byte unaffected. Two shops may have identical display names, employee names, item codes and supplier invoice references. |
| Opening app / login | Clear Arabic UX (shop context where appropriate), manager/employee login, no default production manager access; unknown account/password rejected generically. Rate-limit attempts, protect local credentials, never log secrets. |
| Switch shop / logout | Show current store clearly; handle pending writes/drafts before switching, end current session, clear in-memory context and isolate stored drafts. Never automatically replay old operation in new store. An expired/back-button/reloaded tab cannot act as the former principal. |
| Rename shop / replace or remove logo | Change visible metadata only; immutable ID, inventory, invoices, existing audit records, accounts, licenses, backups and pairing stay correctly bound. Historical invoice identity retained when appropriate rather than rewriting old documents. |
| Edit address/phone/company info | Optional and validated. Distinguish profile data from login credentials and business records; preview impact, audit changed metadata. |
| Change password / recovery | Verify authorization and current credential, safe recovery process, revoke old sessions as designed. Never reset by editing display name. No access to another shop. |
| Add/change/disable employee | Unique immutable ID per shop, role enforcement, revocation effective at backend. Same-name replacement cannot inherit unsaved drafts, chat, sessions or device permissions. Owner-only actions cannot be invoked directly by seller. |
| Reset/recreate shop | Do NOT provide destructive one-click reset. Require explicit owner confirmation, verified backup and clear scope, separate old/new store IDs when creating a different shop. Test failed/cancelled reset leaves data intact. |

## 3. Catalogue/data lifecycle, adaptation and transactions

| Action | Required behavior and acceptance |
| --- | --- |
| Import original dataset | Read all sheets/rows; preserve strings (leading-zero codes), quantities/prices, original labels and provenance; map headers per shop; preview ambiguous/missing columns and errors; no implicit writes during preview. |
| Import different shop dataset | Infer each store's own vehicle, part, brand/origin/category tree and alias mappings. Flexible filtering and editable categories/subcategories; do not impose the original shop's taxonomy, stock or names. Keep raw labels; suggest, not invent, fitment and family mappings. |
| Add data rows | Merge only confidently identified existing item identities after preview; distinguish new products versus updates, warn normalized-code collisions; user confirms. Idempotent upload/retry; immediately searchable after commit. |
| Update from new Excel/CSV | Show diff: which items/fields added, changed, unchanged or ambiguous, preserve unknown values, reject stale preview if concurrent data changed. Support selective columns; do not replace all current inventory by default. |
| Replace entire catalogue | Explicit separate owner-only workflow with validated backup and dry-run impact report. Preserve audit/reference history and pending journals or block until resolved; do not delete unmatched items automatically. Offer archive/reconcile instead. Failed import leaves existing state intact. |
| Add product / edit code or label | Few essential fields, optional details. Validate duplicate codes (including separators/NBSP), values; protect references via stable item ID. Rebuild relevant indexes atomically; no cross-store aliases. |
| Edit category, origin, vehicle, alias, family, location | Store-owned taxonomy; record prior/new value, distinguish label correction from confirmed compatibility. Search/filter immediately consistent; no automatic replacement of original labels or unsupported compatibility claims. |
| Archive / restore / delete | Prefer reversible archive, prevent silent disappearance from prior invoices/history, deny selling archived stock. Hard delete only with explicit authorized scope if safe; preserve references. |
| Price change, count, purchase, sale, return | Preview exact item, old/current/new values and quantity; server-side validation, revision and role checks, atomic journal, idempotency under double click/replay. Purchase cost never silently becomes sale price. Return links original sale, refund uses original transaction values and remaining returnable quantity. |
| Undo/cancel | Cancel before commit changes nothing; reversal a recorded transaction linked to original, protect subsequent actions and enforce safe revisions. All changes attributable to active shop/actor. |
| Search and AI | Correct dialect, typo, code, year, side, negation, price/quantity constraints and context per thread; never carry information from previous store/session. No stock/price hallucinations. Every mutation uses common guarded transaction path. |
| Invoice OCR | Preserve original, match within active shop's data/confirmed aliases; flag duplicate codes, missing page, uncertainty and inconsistent totals; do not invent/commit unknown items. Review all pages and price/stock deltas; duplicate refs scoped to supplier/shop. Safe retry no duplicate purchases. |
| Shortages/alternatives | Group only confirmed compatible parts, optional origin-specific requirement and reorder thresholds; unavailable variant alone is not an actual shortage if a valid alternative exists. |
| History/export/import review | Clear user-local dates, actor and shop scope; all filters reflected in Excel. Export contains only authorized current shop records, including selected day/period and explicit price/cost visibility. No commingled dataset even if codes match. |
| Concurrent use | Revisions, transactions, idempotency and merge conflict rules prevent lost updates or overselling; one accepted write when the same stock is exhausted. Independent actions should progress without silently skipping errors. |

## 4. Phone/device lifecycle and offline operation

Mobile is a device of an authenticated shop, not a second independent owner/account. Offline mode must save actions locally and safely synchronise when a known, trusted connection becomes available; a disconnected remote phone cannot update an offline PC instantly.

| Action | Required behavior and acceptance |
| --- | --- |
| Enable pairing | Authenticated manager enables local listener; short-lived one-time QR and visible confirmation, correct shop name/ID and device role. Trusted LAN/TLS; no Safari certificate warning workaround or public port exposure. Explain offline PC constraints. |
| Pair first phone | Approve exact device and shop; bind immutable device ID and authorized role. Provide a scoped catalogue snapshot/version without other shops' data. Protect local stored data; verify origin and transport. Expired/replayed QR rejected. |
| Pair additional phones | Independent IDs, roles and revocation; manager can list connected devices, last sync, pending activity and rename device label. Two devices may have same display name but never share identity or queues. |
| Change Wi-Fi/IP/hotspot | Rediscover or reconnect safely without requiring internet. Re-pair if needed without losing pending operations. Do not silently connect to another shop using same router, hostname or IP. |
| Phone away from shop / airplane mode | Open after first authorized setup; retain encrypted/isolated cached inventory, images, review drafts and transactions across reload, browser restart and intermittent connection. Distinguish cached/expected stock from current authoritative stock. |
| Photograph invoice offline | Persist original and review state, OCR locally when supported; if deferred, mark clearly as pending. Repeated recognition does not duplicate rows or replace human edits. Preserve unfinished pages; confirm quantities/prices after sync. |
| Create/edit/cancel offline movement | Save stable operation UUID, shop/account/device ID, item identity and revision, occurred-at timestamp; visible queue and status. Update draft only before sync; cancel explicit. No silent deletion or implicit stock commit. |
| Sync later | Authenticate current device/account/shop, validate schema, permissions, version and every UUID; accept once; return per-operation ack/errors and current revision. Independent events may proceed when one conflicts. Replays harmless; preserve unresolved operations. |
| Desktop edits while phone offline | Explain old/current/proposed values for conflict; rebase or re-enter only after explicit review. Never blindly overwrite desktop stock/prices. Repeated retry must not double apply. |
| Pair same phone to different shop | Explicit select/switch with separate storage namespace and key. Preserve/resolve old shop's pending queue (no copying/replaying it into new store); new shop cannot see cached catalogue, images, drafts or chat from prior shop. If a one-shop-per-device policy is chosen, revoke/export/archive the old journal safely before re-pairing. |
| Unpair / revoke / logout | Revoke immediately at server even if device was offline; refuse future sync/write. On next contact inform device, lock/remove active shop's credentials and cache as appropriate. Do not silently erase another user's pending data; controlled recovery for owner. |
| Lost/stolen/replaced phone | Owner revokes old device, approves replacement under new ID. No automatic trust reuse. Explicit owner-controlled recovery of unresolved journal only if encrypted and shop-bound; test stolen token replay. |
| Browser storage eviction / app reinstall | Clear messaging for missing local state and prevention; regular local export/backup of encrypted queue where feasible; confirm synced before deleting drafts. Never claim pending data survived if it did not. |
| Time mismatch | Preserve occurrence vs posting times, flag implausible device clocks, order revisions/IDs rather than device clock alone. Don't show wrong day as confirmed fact. |
| Permissions change while offline | Revalidate each queued action on reconnection; reject disallowed actions transparently. Offline seller must not become manager or see restricted costs/other shop data. |

## 5. Backup, restore, portability, updates and recovery

- Backup per store with schema/version, shop identity, checksum/authentication and enough metadata to review contents. Encrypt/protect sensitive records and document what is/not included (accounts/devices/certificates/drafts/images). Never expose keys/secrets in logs or portable reports.
- Export today's changes or chosen date range independently from a full backup; export does not freeze the app or alter stock. Verify correctness with known transactions.
- Restore same-shop backup only after validation of nested records, IDs/references, quantities/prices and schema; show a preview and a safe, explicit replacement/merge policy. Invalid or partial backup, wrong shop ID, duplicate identity, damaged signature or future schema must not write anything.
- Moving a shop to a new PC is an owner-approved migration, not a silent transfer: verify source/target identity, encrypted backup, pending journals, license/activation compatibility, re-pair/revoke devices as necessary. Different shops cannot accidentally restore each other's backups. A new shop never inherits another's credentials.
- Updates are code-only by default with safe schema migration if needed; pre-update backup + verification, atomic migration/rollback and version check. Preserve existing shop data and identity, do not install a new database on each change. Test low disk, interrupted write, crash/power loss, malformed new schema and rollback with known records on a disposable setup.
- Recovery after failed import, transaction, sync, OCR, backup restore, update, device revocation or restart must surface a clear state and allow safe retry; repeated operation must not duplicate inventory or erase confirmed data.

## 6. Security & acceptance matrix (must test, not just inspect)

Create disposable store A and B with DIFFERENT datasets, same display names, same employee names, same product codes and supplier refs, different prices/quantities and category trees. Give both owners and staff accounts, 2 devices each (including one reused phone). Use synthetic data for write tests and authorized copied snapshots for repeatable regression; never modify original shop data.

1. **Cross-store access:** for every action above, attempt A reading/writing B's ID using UI, direct HTTP, changed parameters, guessed IDs, stale session, wrong role and replayed token. Expect rejection with no side effects; inspect both databases and audit logs after each case.
2. **Storage/cache isolation:** browser reload/back/logout/switch, account removal/recreation, different/identical shop display names, two browser profiles, cross-store query in AI/chat, PWA/IndexedDB and reconnect. No other-store names/stock/cost/images/drafts/exports leak.
3. **Data adaptation:** import differently shaped XLSX/CSV for A/B, verify independent taxonomy, raw provenance, aliases and filters. Retest row add/update, collision, ambiguous headers, rejected rows, stale preview, replacement cancellation and re-index consistency.
4. **Business flows:** sell/purchase/return/count/pricing, confirmed alternatives, quote/price history where implemented, invalid/unavailable stock, duplicate supplier refs within store vs allowed across stores, simultaneous writes, crash/replay, audit/export.
5. **Device flows:** pair/replay/expire/revoke/same-name device, offline away, second phone, resend, conflicts with desktop, same phone switches shop with pending work, stale account role, phone IP change, local hotspot/no internet and physical Android/iOS. Measure speed and accuracy using real supplier invoice holdout when supplied; separate synthetic results from actual devices.
6. **Recovery:** corrupted/partial/wrong-shop backup, valid backup and successful next sale, restore into new install via approved transfer, recovery of pending journal, migration/rollback and clean offline Windows package. Confirm no changes to the original snapshot hashes.
7. **Authorization review:** every route uses active shop scope and role check; test unauthorized operations using separate negative cases. No leaked customer data in logs, package, GitHub or fixtures.
8. **UX:** short onboarding, clear identity, clean status and error messages, compact tables, keyboard-friendly flow, consistent date labels. Ask owner to confirm representative existing and new shop workflows; test with realistic shop data rather than exact scripted examples only.

## 7. Implementation order for Codex

1. Establish the local isolation boundary and immutable shop/account/device identities. Map existing code and migration constraints; choose simplest reliable storage model and document decisions. No destructive restructuring of original shop.
2. Complete secure first-run/login and shop settings; explicitly verify role and session isolation.
3. Adapt import/catalogue, per-shop search/index/aliases and transaction/AI/OCR scoping. Preserve all data and previously working fixes.
4. Harden pairing, offline queue, sync, device/role revocation and cross-shop phone switching.
5. Complete backup/restore/migration/installer safeguards, then execute comprehensive acceptance on two independent stores.
6. Continue the previous unresolved OCR/context/mobile/UX tests and feature backlog; choose local model based on domain benchmarks, not generic claims. Document each verified outcome and actual untested gate. Keep all functionality local and free of mandatory paid services.

**Release rule:** no commercial-ready claim before independent store isolation, correct transaction safety, reliable mobile/real invoice review and clean offline Windows deployment pass. Continue in the same Stocklith repo/main from its latest commit, with small reversible changes. No source/working-tree reset or force push. Dot reviews independently; Codex implements when allowance is available.
