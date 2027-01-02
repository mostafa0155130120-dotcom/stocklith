# Stocklith • feat/counter-authority

## 2 January 2027, Cairo · validation of the isolated pilot

Branch feat/counter-authority, [draft PR 4](https://github.com/mostafa0155130120-dotcom/stocklith/pull/4). Started on 7c2e83e. Application 9cb5c1d, tests and workflow f709d30. Lab deployment dpl_Ebpuv9eTzJB3FQiEQb54L1SxkyVK on [the private invite lab](https://stocklith-lab-53612.vercel.app). HTML, bundled JS and CSS matched the tested local assets byte for byte. Ready returned 200, anonymous account lookup 401. No API credentials or customer records in the build. Hosted OCR is unavailable, upload limit 4 MB, inference disabled. Preserve the invite-only setting and a separate restricted database role.

| Scope | Status | Evidence |
| --- | --- | --- |
| Linked web requests | موجودة ومختبرة في المعمل | Mobile-width browser submitted a request, reloaded, cancelled. SQL-backed API held inventory until counter acknowledgement. |
| Last item | موجودة ومختبرة في المعمل | HTTPS, T1, 1 → 0, one receipt for EGP 125.50, remote request rejected, no pending requests. |
| Stock day | موجودة ومختبرة في المعمل | Second shop T1, 10 + 4 − 3 + 1 = 12. Refund EGP 125.50 after repricing to 175. One subsequent sale after dropped response and ten retries, 11 units remaining and EGP 426 net. |
| Web isolation | موجودة ومختبرة في المعمل | Both owners logged back in over HTTPS. Same employee name in both shops, denial without shop ID and for the other shop, no seller cost/export or owner requests. Both sessions lost access after revocation. |
| Hardware and recovery | تحتاج تحققًا | Two independent Linux stages, ephemeral records and simulated Windows entitlement. Recovery and cloud restore passed locally. No hardware, real printer, Windows installer, or long-term offline trial. |
| Staff permissions | موجودة جزئيًا | Scoped identity and role checks available. Individual permission sets, offline provisioning and change history remain open. |
| Model evaluation | موجودة جزئيًا | The default deterministic path works without external keys. Free Gemini project unavailable behind Google sign-in. No automatic external routing. |
| Full release | غير جاهزة | 1/5/10-user load, recovery generations, staff enrollment, per-action access, old-install upgrade, historic journal matching and the remaining roadmap gates require work. |

Repeat on Linux with the commands in HYBRID.md. Latest local results 19 desktop and 31 hybrid tests, 2 dependency warnings, browser, offline OCR, recovery and restored database all passed. Warm exact-code p95 at 12k/50k was 79.73/127.14 ms on this run. These values are sequential local API measurements. Enrollment duration, remote latency and concurrent throughput are separate gates.

[Windows](https://github.com/mostafa0155130120-dotcom/stocklith/actions/runs/53345946731) passed. The [initial hosted Linux run](https://github.com/mostafa0155130120-dotcom/stocklith/actions/runs/53345946788) passed 30, skipped one Arabic OCR fixture. This batch installs Noto Arabic and checks language and shaping support before testing. Verify the actual counts on the new run. Nothing in the desktop build or cloud runtime changed in this follow-up.

On Ollama 0.40.26, repeat the 12 synthetic label smoke cases with python -m scripts.benchmark_categories. Four groups of three per model, using the actual JSON path. The first run using the same cases and STOCK_MODEL with no task override matched 8/12 by rules. Qwen3.5 2B alone matched 1/12 with three missing after 12 seconds, 4B alone matched 5/12 with no missing. Retaining every rule match then using the model outputs for the four unresolved inputs gives 9/12 and 11/12 respectively. This is a replay on batches of all rows, not evidence of deployed routing accuracy. Do not promote either on these figures. Independent labeled acceptance and repeatability still required.

Next safe slice is to enforce individual operation grants on web submission and counter claim, with revocation between those steps. Keep real enrollment disabled. For a manual trial use a fresh synthetic shop only, load a dummy SKU before linking and never use the same pair on two machines. Stop the lab worker and suspend writes on any mismatch. Preserve pending commands and both journals before any restore. No offline customer upgrade or rollback is required.

## 2 January 2027, Cairo · batch 5 · verification workflow

From 9cb5c1d on feat/counter-authority. .github/workflows/hybrid-lab.yml targets PRs to feat/hybrid-workspace and manual runs. Preserves the existing Windows job. No deployment or external database credentials. Disposable Ubuntu 24.04 PostgreSQL 16, Chromium, both Tesseract language packs and the extended hybrid suite. YAML parsed locally. Hosted result pending. Revert the workflow alone to remove this job. No data migration.

The HTTPS run on lab build 97a6bcb completed the second shop including simulation of a dropped reply after successful submission and ten subsequent sync cycles. Exactly one matching sale remained, ending at 11 units, 42600 piastres. Synthetic shop one remained at 0 with 12550 piastres. Next, check the hosted employee path and CI.

## 2 January 2027, Cairo · batch 4 · scoped employee names

Starting 97a6bcb ([Windows CI](https://github.com/mostafa0155130120-dotcom/stocklith/actions/runs/53345614468) passed). New web staff in the invite lab and explicitly linked shops now use Shop ID and login. An additive staff_login column and partial unique index allow the same name at two shops. Existing users retain their login. New employee rows use an internal UUID and never authenticate in the global path. The team panel displays Shop ID. /v1/counter returns last contact, last confirmed event time, credential availability and a user-filtered pending count. UI distinguishes these timestamps. Existing role presets remain, individual entitlements and Windows offline identity are open gates.

Linux targeted PYTEST_ADDOPTS="-k mixed_employee" python scripts/check_hybrid.py passed one two-shop test covering duplicate names, no global access, cross-shop password denial and counter contact. Both builds, lint, typing, Ruff and 19 unit tests passed. Lab migrations applied to the two known synthetic shops only. Do not drop the column or deploy an earlier authentication service once employee enrollment starts. Use the same schema and freeze logins before restoring. Staging on 97a6bcb also reconciled the second tenant's purchase, repricing and original-price return to 12 units and EGP 251. Next, verify extended tests on this revision and remote isolation after rollout.

## 2 January 2027, Cairo · batch 3 · private web lab

Starts at f023d01 on feat/counter-authority. apps/web/main.jsx now shows waiting, in-progress, rejected, cancelled and issued states with the linked receipt number, and only offers supported commands after explicit single-counter assignment. Disposable enrollment only. An owner can assign one blank lab device and cannot switch the writer back by revoking it. Signup is disabled by default, the hosted lab requires a synthetic owner email and a single-use invitation. backend/cloud/{app,domain,sync}.py and schema.sql add invitation redemption in the account transaction, plus API-only serving. Static packaging in scripts/stage_web.py uses an allowlist. Do not deploy to a real shop.

Linux 3.12 / PostgreSQL 16.2 / Chromium. Both builds, lint, typecheck, Ruff, mypy, npm test (19/19) passed. python scripts/check_hybrid.py --browser --counter-vision "$vision" passed 30 cases, two dependency warnings. Browser passed enrollment, CSV correction, dashboard, mobile sizing, pending sale, reload and cancellation. Temporary desktop recovery and PostgreSQL dump/restore passed. Exact warm lookup p95 for 12k and 50k rows was 35.52 and 68.52 ms locally. No concurrent performance claim. No Windows hardware, printer, actual phones or live customers tested.

Personal [lab](https://stocklith-lab-53612.vercel.app) only. Vercel deployment dpl_CHvdr6bbhb4TmuaFbYxJmEJBCp1T uses the dedicated lab project's default alias (provider target production), separate empty Neon stocklith-hybrid-lab, restricted runtime role, additive DDL. /health, /ready and login screen verified over HTTPS. Synthetic sign-up, logout/login, pairing, empty staged counter pulling stock, offline sale, pending request and reconciliation confirmed online. Real registration closed. Render connection unavailable. No changes to the owner's separate staging database or any production application. Rollback freezes new requests, preserves ledger and pending queue, then restores a compatible lab snapshot. Never revert to a two-writer build on the linked database.

CPU Ollama smoke with backend.cloud.models.infer, no cloud fallback. Two Egyptian queries kept the search qualifiers but also filler words. For فلتر زيت, تيل فرامل, بوجيهات with expected الفلاتر, الفرامل, الموتور the rules matched 3/3, qwen3.5:2b 1/3 in 4.83s and qwen3.5:4b 2/3 in 7.03s after loading. Tiny sample, no new model enabled. AI Studio required Google sign-in. No Gemini free project verified or key used. Remaining work includes independent model evaluation, durable cross-process throttles, mixed employee identity, per-action permissions, recovery generations and hardware gates. Next, include current counter freshness and complete the two-shop checks.


Starting at 74ba278 on feat/counter-authority ([Windows CI passed](https://github.com/mostafa0155130120-dotcom/stocklith/actions/runs/53344507583)). backend/edge/bridge.py and requests.py now drain local movements before claiming one request and stamp the source command, device and actor on the committed movement. A lost acknowledgement is recovered from the journal. Only a staged testdata instance is accepted. No desktop installation changes. Rollback follows ADR 002.

Linux PostgreSQL 16.2, temporary records, fake entitlement and FastAPI TestClient. PYTEST_ADDOPTS="-k issuing_counter" python scripts/check_hybrid.py passed both scenarios in tests/cloud/counter_lab.py. Last unit 1 → 0, local sale 12550 piastres, remote denied, no duplicate. Second shop 10 + 4 − 3 + 1 = 12, net 25100 piastres, then one web sale at 17500 despite a lost ACK and 10 retries. The frozen original extended suite also passed 26 tests, browser, OCR and database restore. No physical devices or remote deployment in this batch. Next, present requests separately from receipts in the browser.

## Batch 1 · serialized authority and durable requests

After the red test the linked path now holds the shop lock, queues the command, and refuses duplicate devices, unsupported catalogue writes, branch creation and import approvals. The unconverted path remains separate. Targeted isolated PostgreSQL test passed, including 10 retries, one sale, 1250 piastres, 0 remaining. The initial extended run passed 26 pytest cases but its browser saw newer code against the earlier schema and failed on missing counter_binding. Readiness now checks both new relations. Repeat on a frozen source tree. Next gate, consume requests through the staged counter. See ADR 002 for rollback.

## 2 January 2027, Cairo · batch 0

Base 7c2e83e766a550e3c300b7be2385ba553cb0e754 on feat/hybrid-workspace. Verified 141 blobs against GitHub in a clean checkout. Five commits ahead of dev/counter-integrity, zero behind, 39 changed paths. Last five in reverse order 7c2e83e, 522238f, 4646435, de1cc71 and c4b53eb. [Windows baseline](https://github.com/mostafa0155130120-dotcom/stocklith/actions/runs/53316868883) green. GitHub deployments and environments endpoints unavailable through this connector. No deployment was visible in the dedicated Vercel lab at preflight.

Linux, Python 3.12, pgserver PostgreSQL 16.2, headless Chromium. Checked .github/workflows/checks.yml, built both clients, ran lint, typecheck, Ruff, mypy and 19 desktop unit tests successfully. The original scripts/check_hybrid.py --browser passed 26 tests, browser scenarios and cloud restore. See [the authority decision and matrix](COUNTER_AUTHORITY.md). The new test_counter_last_unit on the unmodified source returned 200 with an immediate 1250-piastre debit instead of 202. This red test is intentional in the baseline commit. No migration or customer access. Next, prevent direct cloud writes to linked shops.

# Stocklith • feat/hybrid-workspace

## 2 January 2027 • hybrid lab and counter QA

**Resume from the head of `feat/hybrid-workspace`.** Application changes are in [522238f](https://github.com/mostafa0155130120-dotcom/stocklith/commit/522238feaef23ca6eb2a53cb93bedfe95de95f19). This is a development preview. No customer pilot, deployment, live data transfer, installer change or merge to main. Reproduction steps are in [HYBRID.md](HYBRID.md). Earlier entries below are historical.

### Starting evidence

Read README, HYBRID and HANDOFF, then reviewed the lifecycle and roadmap. The starting head [4646435](https://github.com/mostafa0155130120-dotcom/stocklith/commit/464643528b882fd6140096f15dcdcb0128a0b5e9) was 3 commits ahead and 0 behind `dev/counter-integrity` at `4c1cf3d`, with 32 files changed (+4,395 / −21). The changes were Egyptian follow-ups and conflicting imports (`c4b53eb`), the separate cloud workspace and bridge (`de1cc71`), then counter protection and lab verification (`4646435`). The [baseline Windows check](https://github.com/mostafa0155130120-dotcom/stocklith/actions/runs/53312716472) succeeded. The workflow builds the desktop and checks code and unit tests. It does not exercise cloud PostgreSQL, browsers, real inference or the installer. No hosted preview URL, deploy workflow or external deployment status was identified for the starting SHA. Only disposable loopback services were tested.

### What changed and what was exercised

| Area | Change and evidence |
| --- | --- |
| Replication | The test-only bridge checks contiguous local groups, linked purchase records, exact piastres, receipt identity, before/after, quantity, unit and total before advancing its outbox. It checks feed identity and snapshot ordering. Unsupported adjusted purchases pause before sending. A changed reply total paused the bridge and a retry recovered the committed sale without another debit. |
| Conflict review | The owner team view lists up to 25 outstanding warnings and the total. Shop, device, command and payload digest identify a warning. Verified repeat rejection, unrelated success, foreign-shop isolation and removal on exact accepted retry. The server stores a reason and identifiers without retaining the rejected payload. Never recreate a sale to clear a warning. A paused edge still needs human reconciliation. |
| Sync lab | The real HTTP bridge connected to a loopback Uvicorn service. Stopped the listener, counted stock offline, checked transport failure, reloaded, restarted and synced. Exercised both directions, dropped acknowledgement after commit, invalid reply, concurrent local edit during snapshot, refund and purchase. Two retries preserved a stale count of 7 locally and 10 remotely. Restore generation changes halted replication. Cloud tests also covered cursor pagination, independent batch lines, changed replay, simultaneous sale of one unit, rollback, branch isolation and revocation. |
| Import and taxonomy | CSV/XLSX previews expose mapped headings and mapped source values. Focused review preserves absolute row indices. Explicit save retains edits and selections by shop and account with revision checks. Conflicts and model-labelled rows default off. Approval remains atomic. Managers can correct an existing category with an event, revision check and per-shop feedback. Tested a row beyond 100, stale writes, reload, repeated approval and independent feedback. No automatic recategorization of old products. |
| Access and returns | Browser requests pin the account captured at login and recheck on visibility changes. Stale tab API requests and stale logout were refused. Checked staff roles, direct database RLS and cross-shop reads/writes. The web return dialog fetches by product ID within the branch instead of finding the name on page one. The ID endpoint was exercised, but the full long-list return UI was not replayed. |
| Language | An explicit desktop selection of 7 had returned all 21 units. The UI now distinguishes selected items from prior response samples. Availability filtering now updates server conversation state. Reproduced and fixed the lost follow-up after excluding an empty variant. Added cloud Egyptian direction and attached-preposition matching, category lookup and protection against interpreting short or hyphenated SKUs as multipliers. |
| Model routing | At most two allowlisted loopback Ollama tags per task. Invalid configuration disables inference. Validated labels and whole-token query spans, rejection of invented output, simulated provider failure and local fallback. Extracted suggestions cannot fill confirmed context or drive price multiplication. No remote fallback or enabled model by default. Real model measurements below used a separate local runner. |
| Recovery | Verified cloud pg_dump/pg_restore counts, content checksums and RLS flags. Verified encrypted offline archive round-trip and rejection of corruption and a wrong phrase. The extended lab restored a mixed journal into a new PostgreSQL cluster, checked shop identity and a changed sync epoch, then refused a second restore over that directory. Linux tools were mapped into the temporary Windows layout. |
| Schema | The cloud bootstrap adds imports.review, a forced-RLS sync_conflicts table and an index on shop and original SKU. The readiness probe checks for the new review and conflict objects. In another temporary cluster, loaded the baseline SQL and a synthetic import, applied the new SQL, rolled back, reapplied twice and verified the row, default review and forced RLS. Repeat grants on new objects as described in HYBRID. No installed database was touched. |

### Verification record

[Windows CI for the code commit](https://github.com/mostafa0155130120-dotcom/stocklith/actions/runs/53316650896) completed successfully. It covers the offline-safe workflow only.

Linux, Python 3.12.16, Node 24.24.0, PostgreSQL 16.2 from pgserver 0.1.4, Chromium 158, Tesseract Arabic and English. All shop rows and credentials were temporary and synthetic. The counter used a staged records table and stand-ins for Windows startup, entitlement, profile and optional ONNX retrieval.

- Clean npm install with Linux compatibility flags, desktop and cloud builds, 19/19 unit tests, configured ESLint, Prettier, TypeScript, Ruff, mypy and Python compilation passed. The first local unit attempt overlapped the build and missed app.js. Repeating after the build passed. The baseline cloud run passed 18 and skipped Arabic OCR. The initial Chromium wrapper lacked a binary. Both dependencies were provisioned privately for the full runs.
- `python scripts/check_hybrid.py --browser --counter-vision "$vision"` passed 26 pytest cases, with no skips and two dependency deprecation warnings (AnyIO/pytest and Starlette TestClient/httpx). The edge case includes the counter and field subprocesses. The separate cloud browser and dump/restore checks passed. A logged 401 on the initial unauthenticated session check was expected.
- Chromium exercised signup, add, sale, dashboard, grounded chat, CSV review, save/reload and post-import correction at desktop and narrow viewport sizes. Staged counter tests exercised F2/F8, invalid quantities, quote, double confirmation and reprint. Field tests exercised encrypted offline reload, fitment, repeated SKU, replay, linked refund and synthetic English OCR persistence. The synthetic cloud OCR check asserted an Arabic heading, one number and no stock writes. These are limited fixtures.
- Staged transaction tests passed 320 generated slot checks, 14 Egyptian fitment/total turns, 48 insert-oracle turns and eight proposals/cancels. Standalone staged scripts passed 50 social turns plus routing, selection totals and cancellation, ASGI account permissions and revocation, and 49 malformed archive cases. The standalone account and conversation scripts use test doubles.
- On the final run, preview/approval times were 1.672/2.747 seconds at 12k and 10.223/6.798 seconds at 50k. Exact stored-case SKU p95 was 47.44/30.20 ms across 20 warm sequential TestClient reads per size. The prior run before the equality index measured 67.58/401.88 ms. Load varied. Mixed-case fallback, free text, assistant queries and concurrent users need separate measurements.
- Early extended runs exposed an incomplete synthetic shop profile, missing field reader assets and a disabled Unix socket. The fixture supplies the required profile, stages the OCR files and uses loopback TCP. No customer validation or test assertion was relaxed.

### Real local model comparison

Each cell reports correct answers out of 12 and median / p95 milliseconds. Three CPU runs used four threads, context 1024, temperature zero and the same fixed six-way choice tasks in `scripts/benchmark_hybrid.mjs`. Each prompt produced a single constrained letter. Model loading and tokenization were excluded. No real shop content was supplied. GGUF file digests matched the source metadata. No weights or model runtime enter the Windows build.

| GGUF | Category | Egyptian intent | Catalogue choice | Overall |
| --- | --- | --- | --- | --- |
| Qwen3 0.6B Q8_0 | 3 · 568.5 / 869 | 2 · 529 / 1395 | 2 · 636.5 / 751 | 7/36 |
| Qwen3.5 0.8B Q4_K_M | 5 · 438 / 1081 | 4 · 589.5 / 1671 | 4 · 567 / 803 | 13/36 |
| Qwen3.5 2B Q4_K_M | 6 · 999.5 / 1151 | 3 · 817.5 / 947 | 7 · 1065.5 / 1195 | 16/36 |

The 2B model led this small benchmark but selected the wrong vehicle and side in some cases. The models showed strong answer-position bias. Do not rely on these scores for production routing. Sources were Qwen/Qwen3-0.6B-GGUF at 23749fef, unsloth/Qwen3.5-0.8B-GGUF at 6ab46149 and unsloth/Qwen3.5-2B-GGUF at f6d5376b. No Gemini call was made because no verified free-tier credential was available. No paid API was used.

### Next gates in order

1. The Windows account database and cloud login remain separate. Cloud login names are globally unique. Device commands use the pairing owner's authority. Design explicit owner-approved account binding, offline role expiry, revocation and employee attribution before any real linkage. Keep enrollment limited to a blank test stage.
2. Add durable human decisions for conflicting movements with verified receipts and a reconciliation trail. Cover adjusted purchases, unsupported edits, historic receipts, hard restarts, replay after restore and disconnected allocation. Do not auto-overwrite a displaced count.
3. Repeat the model comparison on independent Egyptian, English and Franco inputs through the actual Ollama JSON paths. Use Gemini Free only with verified free access and synthetic prompts. Evaluate real invoice layouts only after separate authorization. Complete mapping templates, unmapped source preservation, resumable background parsing, variant review and conflict UX.
4. Verify a clean signed Windows install and rollback, power interruption, real LAN, Android/iOS, printer and camera, independent security and license checks, distributed throttling, retention and recovery. Verify hosted preview availability separately. Expand CI to the hybrid lab. Keep [the commercial backlog](PRODUCT_ROADMAP.md), including orders, supplier returns, pack conversion, discounts, credit, warranties and shift close, behind Stage 0.
5. No production release or merge to main without owner approval.

---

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
