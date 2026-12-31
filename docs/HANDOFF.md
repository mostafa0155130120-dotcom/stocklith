# Stocklith • dev/counter-integrity

## 31 December 2026 • ready for independent QA

Base `a395602`. Recovery WIP preserved in `f5ae9bc`. Application checkpoint `b8764fe` includes `53e6df8` for posting integrity, server receipts and returns. See [tests](TESTS.md), [shop guide](SHOP.md) and [distribution](DISTRIBUTION.md). Historical entries below refer to earlier builds. Keep this branch out of customer installations.

- Re-test corrections, attached prepositions, side changes after empty results, tags that resemble models, and ambiguous name/code pairs with new independent examples. Owner-entered vehicle fields and evidence from a title are labelled separately. Missing or conflicting fitment can move a result to review. Keep suggestions out of confirmed counts.
- A shortage uses the confirmed pool before picking a representative matching the current code and origin. Required variants stand alone. Unknown quantities block recommendations. Review existing data manually.
- A quote is a reviewed basket. F8 does not commit. A sale writes a scope, line count, immutable group, time and amounts in the existing records transaction. An interrupted response triggers a read-only lookup. The last eligible desktop receipt can be reopened by the same account across sessions. Reversal or supersession invalidates the print view. Historical receipts without a recorded account are never inferred by username. No bulk rewrite or new database schema.
- Refunds preserve purchase cost and use the original sale unit. Older linked refunds could overwrite cost with that exact unit. That specific footprint remains readable and marked for review in history and Excel. Never rewrite old cost automatically. Exceptional unpriced returns stay unknown. A purchase adjustment belongs to the first posting only. Do not allocate it across filtered SKUs or infer profit.
- Restore verification checks movement snapshots, revision changes, complete reversal chains, remaining return limits, archive ownership, grouped purchases and adjusted totals. Legacy diagnosis is isolated and read-only. Never replace a live data root. Encrypted recovery and readable sealed backups serve different purposes.
- On the field device, a manager can fetch an older desktop sale by movement number while connected. The remaining lines survive an offline reload. The server rechecks price, revision and refund limit on sync.

### Next gates

1. Independently repeat the corrupted archives, dropped replies, concurrency, newer-account and two-store scenarios. Review legacy exceptions in isolation. Exercise clean Windows installation, interactive owner recovery, physical device failure, power interruption and an actual schema migration with rollback. Complete licensing, dependency and OS signing review.
2. Test physical Android and iOS on LAN and hotspot, stale permissions, storage eviction, printers and resource use on weaker hardware. Run new Egyptian holdouts. Camera and OCR remain deferred by request, with prior failures preserved.
3. Follow [the roadmap](PRODUCT_ROADMAP.md) for persistent quote IDs, wholesale tiers, approved discounts, purchase orders and partial receipts, supplier returns, unit conversions, supplier aliases, shelf counts, credit, warranties and cash closing. Purchase history and pack estimates do not issue orders.

---

## Historical checkpoint • dev/shop-boundaries

## Independent QA checkpoint (30 December 2026)

Dot independently rebuilt `7be343c` and reran the isolated two-shop, transaction, catalogue, browser and invoice suites; see the independent section of [TESTS.md](TESTS.md). Two high-priority hidden failures remain: attached Egyptian vehicle prepositions can drop fitment and show an incompatible vehicle as a match; pronoun+time price follow-ups can lose context. New three-line Arabic JPEG also failed full numeric extraction on both desktop and offline mobile browser, despite the existing 10/10 desktop fixture score. Prioritize these generalized fixes and real-phone/real-invoice holdout evaluation, not hard-coded examples. No real shop data was changed. Continue from the current GitHub main and preserve original local WIP; this is a development checkpoint, not a customer release. Do not rerun the full conversation.


Started from 00826f1 in a separate checkout. Read [current QA evidence](TESTS.md), [shop lifecycle](SHOP_LIFECYCLE.md) and [product roadmap](PRODUCT_ROADMAP.md) before older notes. This branch is for review. No customer deployment.

## Installation and identity

One Windows installation owns one database and data root. Separate lab processes simulate installations. The test port selector is only active with both test flags. There is no production multi-store selector. Existing directory, activation IDs, shop.json, account credentials and database tables remain in place. First launch without an owner requires a local password. The default label is Stocklith. Leave the username blank for the owner. Operations managers can manage stock, sellers can sell, viewers can search. Owner administration includes staff, pairing, shop setup and backups. Desktop sessions expire after eight hours or thirty minutes without a qualifying POST. Revoking a staff login invalidates its sessions.

The persistent shop-id is separate from the sync-store generation. Draft encryption uses a key derived from the local database credential and authenticated draft identity. Existing desktop drafts are converted when read. A password change keeps the prior owner ID. Field books retain encrypted journal storage under an installation and principal scope. A remembered device can review migration of its legacy book while online. Old unbound books require separate recovery. Data already held on a disconnected device cannot be remotely erased. Do not rely on shared OS accounts for isolation.

## Recovery boundary

New schema 31 backups include shopId, seal and checksum. Authenticated same-install restore keeps accounts, rotates the sync generation, closes device access and requires re-login. A foreign, unsealed or tampered archive is refused. Preserve the entire original installation securely, including its database credential and shop identity. A standalone archive cannot recover a lost computer on this branch. Do not rotate keys or discard old backups. An audited legacy recovery path, cold restore and interrupted migration rollback remain release blockers. The seal authenticates, it does not encrypt an exported archive.

## Next acceptance gates

1. Review field revocation while disconnected, same browser profile switching stores with pending operations, legacy recovery and credential rotation. Test Windows clean install, signed update, migration interruption and rollback using expendable installations.
2. Prioritise field OCR. Repeat the same-image benchmark with unseen suppliers, per-field labels and review of incomplete rows. Keep the original, proposed reading and human correction separate. Current tests do not establish supplier invoice reliability.
3. Expand unconstrained Egyptian dialogue and competing model evaluation. Only local Qwen 3.5 4B weights were available in the inspected runtime. No engine replacement. The UI matrix scores catalogue tools and arithmetic, not generation.
4. Preserve the Stage 1 and Stage 2 queues in PRODUCT_ROADMAP.md. Avoid new transaction types until the Stage 0 gates pass.

---

# Product branding — Stocklith (30 December 2026)

Mostafa selected **Stocklith** as the independent product name, with a blue modular inventory-cube mark. The shop's name is not the product name. The former repository was `mostafa0155130120-dotcom/malek-al-yabany`; the same private repository (ID 1515324962) was renamed to `mostafa0155130120-dotcom/stocklith`, verified after branding commit `265e97b`. Fetch the new remote and latest main before resuming; preserve existing local WIP and do not force-push. Dot updated the README, favicon/PWA icon and visible browser titles, package metadata, and this handoff. The former repository's Git history is preserved. New remote: https://github.com/mostafa0155130120-dotcom/stocklith.git. Use a normal fetch/merge or fresh checkout without overwriting original Codex WIP.

**Compatibility:** do not rename technical IDs or data directories merely for branding. Keep `malek-v1` activation/product identifiers, `MalekInventoryV3` install folder, backup formats, existing draft/pairing/cache keys and database schemas compatible. Existing `shop.json` names/logos and actual shop data must remain untouched. Make the blank-install shop-name default neutral only in a reviewed application change. The internal assistant may continue to be called الملك until a separately approved redesign; no need to rework AI logic for the product name. No shop install or new installer was applied by Dot.

## Owner requirement: shop identity, login and complete data isolation

Mostafa clarified at 17:17 Cairo that this is essential and **in addition to all previous pending fixes** (not a replacement for OCR, Egyptian conversation, search, mobile or other QA). Stocklith is the generic product brand. Each shop chooses its own name, logo and optional details during first-run onboarding or settings; those labels are shown in the authenticated shop workspace and its invoices, not hardcoded to a single business. Provide a genuine login flow, not an unconditional default manager after setup. Separate owner/manager and employee accounts, password management, role checks and session/device revocation; first-run setup can be an explicit secure local onboarding step. Preserve existing shop profiles and credentials during an update.

**Isolation is a release gate:** a customer's inventory, prices, invoices, movement history, chats, drafts, Excel exports/imports, backup data, settings, credentials and paired mobile devices must never be visible to or editable by another shop. Treat each shop/install as an independent immutable identity; do not key access by the display name. The current architecture is local/offline; use independent local installation/data roots and store identifiers per shop, or if supporting multiple shops on one device, scope every database query, exported artifact, cache, cryptographic key, draft and pairing record by an authenticated immutable shop/account identity. Never silently share a catalogue or restore another shop's data. Reject foreign-shop sync journals, backups or tokens unless a separate explicit owner-approved transfer/migration workflow is designed. No mandatory internet, paid APIs or cloud tenancy. Do not touch the real shop data in tests.

Acceptance: create two disposable shops A/B with identical usernames, product codes and invoice numbers but different data; login/logout and switch contexts; demonstrate A cannot read/write B via UI, direct API, search, chat, exports, backups, stale sessions, offline drafts or phone sync (including revoke and reconnect). Verify fresh install setup, shop name/logo customization, employee role boundaries and data preservation in safe update/restore. Test actual offline device behavior when available; do not claim complete tenant isolation from UI-only testing.

## Store-specific catalogue organisation (17:17 Cairo)

Do not hardcode the current shop's catalogue taxonomy: other spare-parts shops may sell different brands, vehicles, product types, manufacturers and inventory families. On each store's independent import (Excel/CSV, multi-sheet), infer the column mapping and proposed categories/subcategories, vehicles, origins and normalized names from that store's own data, with a review/override flow for ambiguous entries. Keep raw source labels, codes, values and provenance; never invent missing fitment or merge unlike products. Allow each shop to add/edit its own categorisation and filters (including grouped origin where appropriate); no shared mutable taxonomy or cross-store learned aliases. Searching, invoice matching, stock shortages and the assistant must use the currently authenticated shop's catalogue and confirmed taxonomy. New rows should be searchable immediately. A blank install starts with no customer's data or private category/alias mappings. Regression: import two different synthetic shop workbooks with distinct schemas and vehicle/product types, verify different correct category trees, matching, search, import/export, manual correction and ownership isolation. Do not overwrite the existing catalogue of the original shop when introducing this capability.

**Required extended acceptance checklist:** read [SHOP_LIFECYCLE.md](SHOP_LIFECYCLE.md) before implementing multi-shop/client support. It records Mostafa's 17:18 request to plan every operation, including first-run/login, store identity changes, catalogue import/update/replace, per-store taxonomy, staff accounts, multiple phones, offline conflict/revocation/switching, backup/restore/migration/update, and two-store end-to-end security tests. Keep all previous requirements and defects. This is an additional release gate, not a replacement for the OCR/AI backlog.

**Commercial product roadmap:** read [PRODUCT_ROADMAP.md](PRODUCT_ROADMAP.md) for owner-requested feature priorities and evidence-based release gates (17:23 Cairo). Quality gates precede new features; preserve all earlier QA, lifecycle and adaptive AI requirements. No action should be considered solved merely because a new feature is added.

---

# Current handoff — interrupted V3.3 candidate / repository cleanup

**Do not restart the project or reread the whole chat.** The last verified published V3.2 was `3756bce0959383dc7ece7df9400ecf783dff8389`. Codex made local structural commit `6faf88b9b61bdcf194685127872f931802da1bb4`, then ran out of credits before completing follow-up feature work. Dot preserved the original working tree unchanged, copied the tracked and non-ignored source files into a separate clone, and continued repository organisation on `dot/repo-cleanup-v32`. The branch contains the interrupted Codex source changes plus Dot's repo-only changes; it is a candidate, not an approved release. The cleanup branch was merged into development main at `22f7b00`; CI passed after `.gitattributes` normalized Windows line endings. Resume from the latest `origin/main` in Stocklith and compare against original local WIP before resuming. Do not overwrite either uncommitted originals or shop data.

## Dot's changes
- Retained Codex's grouped source layout: backend/{ai,api,domain,inventory,invoices,security,storage}, frontend/{src,field,public}, packaging/{windows,publisher}, scripts, tests/{unit,integration,e2e,benchmarks}, docs.
- Retained Codex's five definite dead V3 launchers/voice/visual files removed from the active tree (Install.cmd, Install.ps1, speak.ps1, speech.py, visual_search.py).
- Removed seven obsolete V3-only fixed-ID/legacy fixtures from the active tests; history remains available in `3756bce` (accept3.py, qa3.py, smoke.py, field3.cjs, qa3.cjs, sale3.cjs, transfer3.cjs). Their historical evidence remains in TESTS.md. No active build/import path referenced them.
- Replaced README with a concise product overview, architecture diagram, stack and safe build instructions. Added developer and architecture guides; preserved earlier evidence below. Build staging remains flat for installed compatibility, with explicit release asset manifest; developer setup now provisions a new staging folder rather than writing into source/root. Hardened staging guard against data/testdata/issuer. Added eight synthetic unit tests, explicit disposable QA port selection, formatted Python and JS/CSS, kept lockfile & offline-safe checks. No new business features implemented by Dot.
- Original shop files, runtime binaries and database not changed. No customer data, credentials, photos, generated bundles, model weights or private signing material tracked.

## Evidence from isolated review
- Built the exact regrouped source with esbuild; app staging loaded 11,811 parts and 17 original movements from a copied snapshot on HTTP18644/PG28644, separate from Codex QA. All Python module ASTs before/after style formatting matched. Ruff check/format, mypy (3 typed files), ESLint/Prettier, tsc (2 typed JS service modules), compileall and 8/8 synthetic unit tests passed locally. Installed dependencies were reused; clean provisioning/download and Windows installer packaging were not executed. Lockfile root devDependencies matched package.json.
- Current candidate catalog_cases: 340/340 retrieval inclusion, 38823881 includes all three variants, invoice, chat sale, return, reversal and backup checks passed; transaction suite 320/320 generated slot checks plus guarded writes; regressions and restore_sync passed (CSV collision, replay, compound/comparison, restore then purchase). Runtime checks and ASGI staff permissions passed.
- One old in-memory conversation regression still fails: “ممكن تقولي عندي كم قطعة من النوع الياباني” is routed as search instead of aggregate. Reproduced on the V3.2 baseline as well as current regrouped candidate; do NOT suppress this test or call it fixed. Keep for Codex.
- New synthetic invoice variants: 10/10 correct code/qty/unit pairs, but only 2/5 complete documents (missing total or date/reference; extra empty row in two). Offline browser English OCR + reload passed. No physical device or actual supplier invoices. Chrome layout measured 8/16/2 visible cards with zero horizontal overflow; the first test omitted Settings because port 18644 was misidentified as a mobile client. After allowing the isolated QA port, rebuilt final web assets and all seven page navigation passed. On the fixture invoices, English fields passed but Arabic declared total was missing (expected 4252.50, actual 0/empty), so the end-to-end invoice test failed. Do not merge or release this candidate as fully fixed.
- Staging bundle has new module names; check the updater, package manifest, legacy installed files and interrupted update rollback carefully before publishing a new Windows installer. An ephemeral Ed25519 test key verified all 26 signed-update entries and rejected a changed server.py. No private publisher key used; no apply/rollback or final Windows installer test, and no production deployment. Existing V3.2 installer remains a separate artifact.

## Resume in this order
1. Fetch the branch/PR and inspect diff from `6faf88b`. Preserve any local WIP, use a new isolated staging directory and verify dependency/bootstrap/build paths. If the branch is not merged, continue there or integrate by a normal reviewed merge; never force push.
2. Complete feature work from the independent V3.2 backlog: Arabic OCR holdout and actual mobile/receipts, contextual negation/compound quantities, aggregate query regression, compatibility review, and field sync. Do not hard-code fixture values. Retest with fresh holdout and document pass/fail/untested. Do not label as commercial-ready.
3. Rebuild and verify a customer package only after app regressions, clean Windows and real devices, and licensing/signing gates. Do not update the shop or change stock, credentials, or pricing during QA.

---

# 3.2 review checkpoint

Follow-up from 081e160. Backend 4c980c2. UI and OCR ce03214. Tests and packaging c19eb84. Final field reader and docs follow these commits. Shop app and database untouched. Do not run QA against customer storage. Runtime is unchanged and the local LLM was not switched.

## Priorities for independent review

1. Physical Android and iOS over trusted LAN, changing IP and airplane mode, low memory, actual supplier images, HEIC, perspective and shadows. Review high-confidence wrong glyphs. Printed second pass assumes separated glyphs, Windows fonts on desktop and clean columns. Phone suggestions are text-derived with arithmetic hints. No calibrated per-field confidence. Confirm split-page totals by hand. No independent 200-image corpus.
2. Expand human holdout for ambiguous short codes, makes versus models, reverse-order code text, quantities, multi-item commands and price history. Current history response reports the last recorded change. No full historical price reconstruction. Compare large models only if available and permitted.
3. Review actual alternatives and category suggestions. No catalogue-wide recategorization, compatibility guesses or merges. Import flags collisions but permits reviewing unaffected rows.
4. Validate cross-store browser profiles, delegated access and an actual cold disaster restore. Draft keys scope automatic loading, not encryption against a person controlling the browser. Legacy drafts are not auto-migrated. Check recovery of inbox, browser drafts, certificates, accounts and pairing separately. Test interruption during update and genuine database migration before shipping.
5. Independent Windows signing, license and dependency audit still pending. No claim of release readiness.

---

# V3.1 acceptance checkpoint

Start at e5ffdbb plus documentation. The application changes are 2d39aa4 and ecdcdd9 after 278b60f and c5f0a45. See TESTS.md for exact test scope. No production cutover. Keep V3 and V2 separate. Preserve the existing current-user encrypted snapshot and original code. An earlier isolated restoration compared 11,859 rows before QA cleanup. Take a fresh verified snapshot before any future deployment.

## Verified in isolation

Local build, guarded writes, routing checks, offline OCR draft persistence, timestamps, UI sizes, pairing simulation, update integrity and rollback. See DISTRIBUTION.md for the separate customer patch. The setup SHA-256 is DD3E3B0279872A37ADCEDE6D8A45E4249F3A5BF68BA3EF3ABEF2EF6AD9560E77.

## Still incomplete

- Model comparison and real holdout, composite requests and exhaustive code/price ambiguity. Reload restores same-tab messages within current session window. No durable multi-conversation browser.
- Human confirmation of family groups and structured fitment. No guessed mass edits. Unknown origins and duplicate codes remain for review. Separator collisions are blocked pending manual resolution.
- Phone OCR produces editable text. No reliable structured offline parsing or verified HEIC across devices. Physical Android/iOS, trusted certificates, hotspot and address changes, recovery from interrupted multi-page review and actual supplier invoices remain field tests. Split the planned corpus by supplier and layout. Compare identical image bytes on desktop and phone.
- Historical offline operation times remain unknown. Device clocks need validation. Imports reject formula cells rather than evaluating them. Test messy sheets, recovery, isolation across customer installations and full cold restore under power loss.
- Check machine lifecycle, clean offline Windows, low memory, package notices and redistribution rights, installer signing and trusted updater delivery before sale. No separate type checker or linter run. Do not treat historical V3 results below as new passes.

---

# V3 checkpoint

Base main b08a1f533d13ddd1b5dbfa389e47b2e7d879bfb0. Implementation commit 991c689e18107dad4e3cb65471aa4405f6e90101. This checkpoint is a documentation follow-up. Use git log -1 for its own hash.

## Completed and exercised

See TESTS.md for measured results. The V2 working files were preserved locally with the live backup, outside the synchronized repository. V2 and V3 databases compared equal to the snapshot at handover. They are independent thereafter. Do not run integration fixtures against a shop. QA was stopped after the acceptance tests.

- server.py, inventory3.py, assistant_local.py, offline.py, mobile.py, orders.py, paper.py implement typed interactions, grouped stock, guarded import preview, backup restore, audit exports, local approval, journal, OCR and review changes.
- ui.jsx, Panels.jsx, Order.jsx, web/index.html, web/field* implement catalogue, transaction, import, health and field views.
- package.json, setup_local.py, package3.py, setup.cs, Start.cmd update packaging. Voice, visual product search and barcode code are disconnected. Historical files remain in Git. The V3 package excludes speech and CLIP models and product scanner modules.
- qa3.py, accept3.py, bench3.py, check_conversation.py, smoke.py, ocr3.py, qa3.cjs, field3.cjs, transfer3.cjs and sale3.cjs cover separate acceptance paths. Test scripts require the fixture order in TESTS.md.

## Remaining before commercial release

1. Measure independent Egyptian questions, unsupported commands, real latency, ambiguities and competing local generators. The router still mixes rules with generation. Add task-level scoring and validate every extracted value. Guard concurrent sessions and test lock contention.
2. Complete independent desktop users, fine-grained permissions and per-customer app roots and ports. Do not claim simultaneous tenancy on one account. Add encryption at rest for Windows sensitive files and browser order drafts, idle session expiry, revocation tests and rate limits. The field journal is encrypted separately.
3. Improve mapping for merged cells, persist resumable import jobs and progress, giant-file pagination, full source provenance, duplicate resolution UI and manager-approved merging. Add robust schema/checksum validation and configurable automatic backup schedules. Benchmark indexing. Validate interrupted migrations.
4. Complete supplier-specific editable mapping, perspective and shadow correction, supplier templates, independent real invoice evaluation, cancellation and correction workflows for every document field. Mobile image inbox is separate from approved invoice archive. Field bulk imported files require additional review of actor attribution and role boundaries.
5. Test real devices, storage pressure, browser eviction, certificate lifetime/rotation, address changes, device discovery, mobile background limits, expired QR and requests, power cycling, mid-request disconnects, photo upload and conflict handling across stores. No native mobile binary or background daemon. Journal currently allows one outstanding change per item. No live remote connection.
6. Complete reproducible dependency pinning and binary license inventory, independent security review, clean Windows install without Internet and low-end performance, process supervision, repair, signed offline updates, rollback and installer signing. Do not market this as production-approved.

Developer host only: local MalekV3 directory under Documents/Codex contains app, safety, installer and CustomerTest. Keep all of these out of Git. Do not distribute developer app or test activations. Follow DISTRIBUTION.md.
