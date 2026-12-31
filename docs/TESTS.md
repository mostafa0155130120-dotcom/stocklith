# Test suites

## Counter integrity • 31 December 2026

Application checkpoint `b8764fe` ran in three freshly staged Windows QA roots with independent credentials, data directories and PostgreSQL clusters. A and B were synthetic. Only catalogue parts were loaded from an authorized private snapshot in the third lab. No customer credentials, private fixtures or QA output are distributed. Times below are local wall-clock observations with some suites running concurrently.

| Area | Observed result |
| --- | --- |
| Clean checkout | Offline npm install from cache, build, Ruff, formatting, configured strict mypy on 3 modules, ESLint, Prettier, configured TypeScript checks and 15 unit tests passed. npm warned about ESLint 9 support and package lifecycle scripts. |
| Egyptian dialogue | The prior build reproduced 5/15 on an independent set. The replay passed 15/15 with p50/p95 5/43 ms and 44/44 on the older set at 15.5/32 ms. Both sets are now regression tests. Checks included IDs and expected answer fragments, with no unexpected stock action. Private scripts stay outside Git. |
| Other language tests | 14 fresh synthetic turns plus a two-SKU proposal, 48 insertion-based turns plus 8 cancelled proposals and 320 generated slots passed. Chrome passed 205 turns against the catalogue API at p50/p95 55/77 ms. Another UI test checked no-hit follow-up, corrections, displayed prices and unchanged revisions. These suites overlap. Only a local Qwen 3.5 4B manifest was available. No head-to-head model result. |
| Retrieval | 340 inclusion checks on 11,811 original part IDs. A separate 200-query sample with seed 9153201 ranked the expected ID first 185 times, within three 198 times and within ten 200 times. Median/p95 8.6/27.3 ms. All first results had the literal name and code. Ties require identity review. The sample differs from earlier review seeds. |
| Inventory | Both insertion orders, country plus exact SKU, paging, availability, family thresholds, priority data review and Excel agreement passed. A pooled balance of 7 at minimum 10 proposed 4 units. Unknown quantities suppressed recommendations. |
| Manual finance | Sales, returns at the original price after repricing, unchanged purchase cost, adjustment on the first purchase line, stale orders, oversell, grouped reversals, replay and independent sync conflicts passed. UTC and Cairo browser clocks at 22:05 UTC produced the same following business date. Workbook IDs, q and type filters, unit snapshots, signed line amounts and net values matched history. Raw deductions stayed outside sales. |
| Receipt failures | Chrome executed a real server commit then aborted delivery. One sale, server group, timestamp, units and totals survived repricing and a fresh session. A blocked request before transmission stayed uncommitted. Seller/viewer isolation and stale or reversed print protection passed. A separate API check restarted the lab A server and compared the entire proof after a price change. Print content was intercepted in the browser. |
| Restore | 49 damaged synthetic archives rejected by structural checks. Tests included false partial reversal, missing snapshot fields, forged links, inconsistent totals, orphan purchases, wrong group size and invalid receipt metadata. A partial reversal did not subtract the full sale in the ledger. Four altered HTTP restore previews failed without changing the shop version or last proof. Same-install restore with subsequent purchase passed. |
| Recovery and updates | The owner settings download, cancellation, incorrect phrase, ciphertext mutation, target identity, existing directory and record equality after PostgreSQL restart were exercised. The Windows launcher compiled. Its two-stage preview pipe ran in a separate lab. Signed update lab used a disposable issuer, rejected an altered payload and damaged rollback code, preserved old and later PostgreSQL rows on rollback and simulated an interrupted update marker. No database schema migration occurred. |
| Access and offline | Two shops with matching names, staff, SKU and supplier reference, four loopback devices, revocation, role restrictions, foreign backups and journals, per-account favourites, durable chat and recreated employee isolation passed. Chrome offline retained an encrypted basket and older receipt after reload. Two-line sale replay and an older desktop return after repricing used original amounts. |
| UI | Layout observed 8 full cards at 1366 px, 16 at 1920 and 2 at 390 with no horizontal overflow. F2/F8, repeated SKU, double click, quote, reprint and supplier history tested. A seven-piece shortage at three units per pack proposed three packs. No stock change from the calculation. |

Physical phones, printers, clean offline Windows installation, Authenticode, actual power failure, migration across schemas and weak-device performance remain unverified. Image capture and OCR are deferred. Earlier failures still gate release.

### Reproduce safely

Use the isolated setup below. Keep lab credentials in the process environment only. Start with blank A and B and set SHOP_A and SHOP_B. Set QA_ADMIN to A's test password before the remaining commands.

```powershell
node tests/e2e/isolation.cjs
$env:MALEK_QA_URL="http://127.0.0.1:18644"
foreach ($case in "audit_totals","shortage_filters","blind_fitment","fitment_oracle","field_orders") {
    python -X utf8 "tests/integration/$case.py"
    if ($LASTEXITCODE) { throw $case }
}
foreach ($case in "receipt","field_orders","counter","supply","business_day","recovery","workspace","shortage","grounding") {
    node "tests/e2e/$case.cjs"
    if ($LASTEXITCODE) { throw $case }
}
```

For the server restart check use `python -X utf8 tests/integration/receipt_restart.py record <file>` on A after recording a synthetic purchase. Choose an unused .receipt-test filename in that lab's server folder. Restart only A without other transactions and repeat with `verify` in place of `record`. For structural checks, copy `tests/integration/check_postings.py` to a separate staged lab beside validation.py and run its bundled Python. See [distribution](DISTRIBUTION.md) for the separate recovery and update labs.

For catalogue tests select port 18643, its own QA_ADMIN and QA32DIR. Run the catalogue commands below with `python -X utf8 tests/integration/rank_identity.py` and `node tests/e2e/accounts.cjs`. Avoid parallel changes during restore and receipt comparisons.

---

## Independent Dot review — 30 December 2026

Reviewed application commit `7be343c` from a fresh local checkout. Three disposable installations used separate data roots and ports (A 18644/28664, B 18645/28665, catalogue 18643/28666); the catalogue was seeded from an authorized read-only snapshot of 11,811 parts and 17 movements. No writes were made to the real shop.

| Verification | Independent result |
| --- | --- |
| Source quality | Fresh build, lint, typecheck and 10/10 unit contracts passed. |
| Two-shop and account boundaries | Repeated the isolation/browser suite: four loopback devices, paired access, owner setup, roles, revocation, duplicate business identifiers across installations, scoped backup/previews and stale workspace passed. |
| Catalogue | 340/340 target-inclusion checks; Excel quality counts matched 453 unknown balances, 3,475 missing prices, 2,529 duplicate-code rows. Not a top-result precision score. |
| Transactions and recovery | Transaction validation, 320/320 slot checks, linked returns, replay, duplicate invoice, manual totals, invalid batch, simulated Cairo midnight, Excel, same-install restore and new purchase passed. |
| UI and dialogue | 8/16/2 fully visible cards at 1366/1920/390; no horizontal overflow. Existing 205-turn browser matrix passed (27 ms median, 35 ms p95); independent blind questions exposed defects below. |
| OCR regression | Existing 10 synthetic PNGs: desktop 20/20 exact code/count/cost lines and 10/10 complete numeric documents (0.50–0.82 s for these variants). Offline mobile viewport 17/20 exact lines and 3/10 documents (1.76–3.06 s). English draft persisted offline. Neither is a physical phone test. |
| New held-out synthetic Arabic invoice | Three lines, long descriptions, Arabic-Indic digits, lightly rotated compressed JPEG, supplier, reference 9127, date 2026-12-27, total 6001.25. Same bytes desktop/post and offline mobile UI. Desktop HTTP 200 in 2.20 s: only 2 rows, one exact code/quantity/cost, empty supplier/reference/date/total. Offline UI in 3.85 s: garbled reference, line numerals and total, zero fully correct numeric rows; the proposed reference 9127 appeared separately. No approval performed. |

### Open regressions for next implementation

- **High — Wrong vehicle is presented as a real match.** Synthetic A held a right Verna fender and left Lanos fender, but no left Verna fender. `في رفرف شمال للفيرنا؟` returned the Lanos fender as available (not a suggestion). Parsed entities omitted the vehicle; the query became `رفرف شمال`. Normalize attached Egyptian prepositions (للفيرنا, للانوس etc.) generally, preserve car/part/side on a no-hit, and never relax fitment without a visibly separate suggestion/clarification. `طب اليمين منه؟` returned the right Verna item in this fixture, but the car was still missing from parsed context.
- **High — Follow-up context.** After `واللانوس شمال؟` returned the correct left Lanos item, `سعره كام دلوقتي؟` returned “مش لاقي تطابق واضح” and no items. The first repetition took about 10.1 s; the second also failed. Test pronouns, temporal modifiers, no-hit follow-ups, new vehicle switches and context resets on held-out examples.
- **Passed blind controls:** the query for a COROLLA 2015 rear-right lamp excluded wrong side/front/vehicle decoys; “هاتلي أرخص واحد موجود فعلاً مش اللي خلص” chose the in-stock 430 EGP item, not the out-of-stock 110 EGP item. Japanese follow-up kept the appropriate constraints; typo-rich Sunny water-pump query below 500 excluded the oil-pump decoy and switched to Corolla correctly. “لا مش عايز أبيع حاجة سيب المخزون زي ما هو” produced no write token.
- **High — Arabic OCR generalization.** Above new JPEG invalidates any claim of universal desktop accuracy. Desktop and mobile must preserve source image and incomplete lines; keep extraction, confidence, catalogue matching and correction separate, never silently drop a line or approve an unexplained difference. Evaluate unseen real supplier invoices with correct per-field labels, supplier-disjoint holdout and physical device capture/reopen; do not tune only to this fixture.
- **Release gates:** no physical Android/iPhone/TLS/real camera, no real invoices, no comparative local-model benchmark, no true off-machine cold restore or interrupted DB migration. Existing seal protects authenticity only; lost-machine recovery is currently blocked. CI validates development source, not retail readiness.


## Current review branch • dev/shop-boundaries

All mutation tests use disposable stores. Three local processes use distinct roots, PostgreSQL directories, credentials and HTTP ports. The catalogue fixture was copied from an earlier isolated QA database in a read-only session with 11,811 part records and 17 historical movements. No original accounts or live writes. Tests add synthetic rows, so use a fresh clone for repeatable catalogue baselines.

| Surface | Evidence | Limits |
| --- | --- | --- |
| Identity | Two blank lab installations completed owner setup in Chrome. Same display name, staff name, SKU and supplier reference, different prices and balances. Different CSV layouts applied and became searchable. Foreign cookies, stale workspace, cross-session previews, foreign backups and grants rejected. Recreated seller saw no prior draft. | Separate installation model. Shared Windows profile, offline switching and root cloning need independent review. |
| Devices | Four loopback clients, two per shop. Approval, role checks, used ticket poll, wrong shop, viewer write and revoke exercised. First connection race reproduced and listener changed. | No physical Android, iPhone, camera, TLS trust, router changes or hotspot tests. |
| Search | Catalogue inclusion 120/120 original codes, 60/60 compact, 100/100 full names, 60/60 name plus code. Quality export row counts matched search. Desktop and narrow browser layouts opened. | Existing seeded sample. Inclusion is not guaranteed top rank. |
| Dialogue | 320 structured slot checks. Chrome ran 205 turns using 50 part and car combinations, follow-up filters, hypothetical totals and five origin aggregates. Latest pass median 31 ms, p95 39 ms from input through response and button readiness. Compared counts, returned item identities, prices and quantities with manual search. No proposed write. | Generated matrix with a shared catalogue search path. No independent annotated human conversation set or LLM comparison. |
| Desktop OCR | Initial 2 of 5 complete numeric documents. After RTL label and header fixes 5 of 5. First run on five additional layouts 4 of 5. The missed date separator was then fixed and the regression rerun reached 5 of 5. Both languages passed the thousands separator fixture. Unresolved second page blocked confirmation. | Canvas PNG only. Checks line count, code, quantity, cost, reference, date and total. Supplier and description quality unscored. The additional set is now a regression suite. |
| Field OCR | Identical ten PNGs, Chrome mobile viewport offline. Final proposed text contained 17/20 exact code, count, unit and line total rows. Three of ten had both rows plus reference, date and total. Repeated English scan preserved one draft across offline reload. | Still failing. Checks presence, not absence of extra OCR noise. Local printed suggestions are untrusted. |
| Signed update | Synthetic Ed25519 key, all built web assets, changed asset rejection, file apply and rollback, simulated pending marker, post-update data sentinel preserved. | No real issuer, Windows installer, database migration or physical power cut. See [distribution](DISTRIBUTION.md). |
| Integrity | Sales, stale revisions, repeated confirmation, linked returns, manual totals, duplicate keys, independent sync/replay, authenticated restore then purchase. Simulated Cairo 23:58 to 00:05 retained separate times in Excel with one deduction. | Controlled clock and local PostgreSQL, no power-loss or disaster recovery exercise. |

### Reproduction on disposable Windows roots

Use npm ci, npm run build, npm run lint, npm run typecheck and npm test. Use the Python checks in .github/workflows/checks.yml. For each lab, copy dist into a **new** directory with a clean local runtime. Never point a lab at an installed customer. Start each from its own directory with the bundled interpreter.

```powershell
# In separate terminals choose A, B or catalog before starting the matching root
$env:STOCKLITH_LAB = 'A'
.\runtime\python\python.exe -X utf8 server.py --test --isolated-qa
```

A uses HTTP 18644 and PG 28664. B uses 18645 and 28665. The catalogue uses 18643 and 28666. Supply SHOP_A and SHOP_B as different random lab passwords of at least ten characters in the test process. Run node tests/e2e/isolation.cjs with blank A and B. It creates both owners if absent. Later runs use the same credentials.

For the catalogue lab provision the authorised fixture privately, create a test owner and set QA_ADMIN for the test process. Set QA32DIR to an empty private fixture-output directory outside Git. Python integration scripts need openpyxl. Browser checks use installed Chrome. Run one at a time.

```powershell
python -X utf8 tests/integration/catalog_cases.py
python -X utf8 tests/integration/transactions.py
python -X utf8 tests/integration/regressions.py
python -X utf8 tests/integration/restore_sync.py
node tests/e2e/layout.cjs
node tests/e2e/domain.cjs
node tests/e2e/invoices.cjs
node tests/e2e/arabic.cjs
node tests/e2e/receipt_variants.cjs
node tests/e2e/field_variants.cjs
node tests/e2e/offline.cjs
node tests/e2e/accounts.cjs
```

Run tests/integration/accounts.py and runtime_checks.py from a fourth disposable built tree alongside server.py with its bundled interpreter. They stub storage or time. Do not point them at a running store.

For field acceptance, label original image hashes, supplier and layout IDs, capture conditions, header values and each line field independently. Keep a supplier-disjoint evaluation partition frozen before tuning. Match the same bytes on desktop and both physical phones. Report missing and additional rows, exact numeric fields, description corrections, cold and warm timings and all blocked or erroneous approvals separately. No real corpus was supplied in this run.

---


Current test entrypoints live under `tests/unit`, `tests/integration`, `tests/e2e`, and `tests/benchmarks`. Historical V3 fixtures that reset fixed IDs have been removed from the active tree; their evidence remains below, and the scripts remain available in Git history at 3756bce. Never run historical scripts against a shop or a populated QA clone.

---

# 3.2 QA on the Windows development host

Snapshot clone seeded with 11,811 parts and 17 log entries. No source credentials, writes or deployment to the shop. PostgreSQL 28663 and API 18643. Separate synthetic rows used for stock changes. Run only on a disposable clone. Tests require the development runtime, Playwright Chrome and Python with openpyxl. Run account32.cjs last because it enrolls a manager.

| Check | Verified outcome |
|---|---|
| qa32.py retrieval | Seeded 340 queries over the original catalogue. Target ID included in up to 500 matches for 120 literal codes, 60 with hyphens removed, 100 nonempty full names and 60 name plus code queries. This measures inclusion, not top-one precision. Empty names are not searchable by name. |
| Fitment and chat | Six results for Toyota Hiace rear lamp 2010. Spelling aliases and 90 Hilux returned matches. 21 Nissan pump matches. The 27/31 query retained the part and returned five candidates. Five-unit follow-up retained pump context. Repeated code retained three choices after the price question. qa31.py passed 320 generated slot checks, median 12.7 ms and p95 28.3 ms on the last run. |
| qa32.py writes | Wrong thread rejected, natural confirmation recorded a priced sale, repeated token rejected, word-number hypothetical correct, linked return valued at original unit, undo return then sale restored stock. Unresolved and unaccounted pages rejected by API. Explicit empty-page reason allowed preview. Rejected malformed legacy bill. |
| extra32.py | CSV punctuation collision warning. One stale event plus one independent event and replay. Future clock flagged. Two-line sale draft and country comparison. Actual restore with a valid bill then successful new purchase. |
| Export | API and workbook row counts matched for unknown quantity 453, missing prices 3475 and duplicate-code rows 2529. Nonexistent history search returned header only. No verification of every exported cell. |
| invoice32.cjs | Synthetic two-line canvas in English and Arabic. Fast API 904 and 759 ms on a measured run. Both read number, date, both codes, quantities 2 and 3, costs 250.50 and 1250.50 and total 4252.50. Three conflicting code choices flagged. UI blocked review after choosing and checking both readable lines while a second blank page remained unresolved. |
| arabic32.cjs | Same Arabic PNG generated by invoice32.cjs. Chrome 390×844 offline after assets cached. Raw Tesseract misread numerals. Additional printed-glyph comparison recovered reference, date, rows and total in 3675 ms including OCR. Two known catalogue codes supplied to the helper for direction. This is a development fixture, not a holdout or physical camera test. |
| Browser and accounts | account32.cjs exercised real login, seller draft persisted in IndexedDB, deletion and 401, same-name replacement with distinct ID and no previous rows or prompt. phone31.cjs tested repeated English OCR without duplicate text and offline reopen. qa31.cjs measured 8, 16 and 4 complete cards at widths 1366, 1920 and 390 with zero overflow. |
| Other checks | Regression31 transaction cases, ASGI roles, clock-controlled midnight replay, spreadsheet formatting, compileall, Node syntax checks and esbuild passed. No separate lint or typecheck configured. |

Results below are from prior builds.

---

# 3.1 evidence • Windows developer host

All stock writes used isolated QA or memory. The catalogue clone had 11,811 parts before synthetic additions. PostgreSQL QA ran on 28663 with API 18643. Scripts that call this port write test records. Verify the isolated configuration before running them. Do not run fixed-ID V3 fixtures on a catalogue clone.

| Verified at the specified layer | Result |
|---|---|
| qa31.py, real API and isolated PostgreSQL | 320/320 generated slot checks across 80 four-turn sequences after fixing conjunctions. Earlier 260/320. Last median 6.5 ms, p95 27.7 ms. Tests part/car/side only. Also tested invalid writes, stale replay, sales and returns. |
| regression31.py | Origin follow-up and reset, ambiguity, year versus quantity, cheapest available, hypothetical calculation, invoice reference variants and manual total, invalid batch preflight, two events on one item replayed twice, actual XLSX values. |
| checks31.py | Simulated Cairo 23:58 on 30 December to 00:05 on 31 December with in-memory storage, real sync handler and Excel writer. One deduction. Missing log reference rejected, custom code zero padding, formula rejection, mocked OCR for Arabic separators, invalid date and 57-013. |
| accounts31.py | ASGI with mocked persistence tested viewer denial, revocation, login throttling, logout. |
| Chrome | qa31.cjs measured 8/16/2 visible cards at 1366/1920/390 with no body overflow. Local pairing harness passed QR decode, matching code approval, refresh, revocation and manual reconnect. Simulated browser trusted the test certificate. |
| phone31.cjs | Browser network disabled after caching. Synthetic English image read locally in 1.305 s, including invoice 13579, quantity 2, unit 625.25 and 1250.50 total. Text survived reopening. Earlier language order misread reference. No phone hardware tested. |
| Desktop OCR | Earlier isolated fast API run with five synthetic six-line invoices measured 1.49–2.45 s. All 30 quantity and unit pairs matched. No inference about field accuracy. |
| Packaging | Installer extracted on build PC, empty catalogue and inactive entitlement. Signed code archive matched extracted modules. Tampered payload rejected. Applied and rolled back in isolated customer copy with sentinel data. |
| Build | esbuild, Python compileall and JS syntax checks passed. No standalone typecheck or lint script configured. |

### Model evidence

Qwen 3.5 4B local Ollama in earlier constrained routing trial scored 3/6 in each configuration. CPU, partial and full offload medians were 1.135, 0.925 and 0.335 s respectively. These are small classification probes. The catalogue path bypasses that model for recognized lookups.

facts31.py passed 32/32 synthetic price and quantity pairs with oracle facts provided directly to Qwen 3.5 4B. First response 12.94 s, warm median 2.376 s, warm p95 2.692 s, observed model VRAM 1.92 GB. Four rows and a small set of templates. This does not validate routing or retrieval. No independent human holdout yet. Nile and Qwen 9B downloads incomplete, Jais access unavailable, no scores or model selection claim.

### Still open

See HANDOFF.md for remaining gates. Previous V3 results below are historical.

---

# V3 acceptance record

The Windows developer machine hosted a separate PostgreSQL QA database and test API on 18643. Real shop data was excluded from the test fixture. The installer was extracted into a separate fresh folder on that machine. Testing that folder does not qualify as a clean machine test.

| Check | Evidence |
| --- | --- |
| V2 protection | Existing branch main at b08a1f5 matched the common local sources. A separate local snapshot and SHA-256 were created before edits. Full decoded payload compared equal before migration and after restore into a blank V3 owner database. |
| Automated checks | Python compileall, JS syntax checks, esbuild bundle, Prettier, git diff checks. No separate TypeScript check or complete static lint suite. |
| Text | check_conversation.py guarded 50 non-search turns and pending cancellations. smoke.py checked compound requests and receiving. bench3.py sent 204 synthetic turns, 204 expected operation labels, expected ID in top three for 192/192 targeted requests and 0 direct writes. Median 17 ms, slowest 7.16 s on that warm run. Another run took 11.9 s for a cold conversational query. |
| Limits of the text test | 12 synthetic catalogue codes with repeated phrasing patterns plus 12 conversational prompts. Conditional calculations are scored as lookup. The score measures labels and IDs, not quantity correctness or general Egyptian comprehension. No independently authored hundreds-question holdout, alternative model comparison or representative CPU floor yet. |
| Stock and files | qa3.py verified 2 worksheets, merged title, Arabic and English headers, CSV update with a missing balance and invalid row, filters, unknown price, duplicate guard, confirmed alternatives, template and exports, stale revisions, UUID replay, snapshot restore equality. |
| Transactions | accept3.py exercised a price proposal with old price, confirmation replay, two-line sale, return, price, count, receiving, duplicate rejection and reversal. |
| Chrome | qa3.cjs counted 8 fully visible cards at 1366×768, 14 at 1920×1080 and 2 at 390×844 with no body overflow on the fixture. sale3.cjs tested minimal creation, instant search, two-line F2 sale and persisted balances. |
| Pairing | QR decoded from a screenshot, desktop approval, refresh, revoke, manual code recovery. TLS tests loaded only the generated CA into the Python test client, checked unauthorized state, viewer/seller/manager and revocation. No OS trust store was edited. |
| Offline | field3.cjs queued a deduction offline, closed and reopened the tab, and verified the committed balance on reconnection. transfer3.cjs moved the encrypted file between separate browser contexts, then reconnected the first and verified a single deduction. These used the loopback secure context. No phone reboot or physical USB was tested. |
| Documents | ocr3.py rendered two PDF pages, matched both rows of a tilted fixture, and extracted quantity and cost correctly for 12/12 rows across four synthetic English column layouts. Test client API deduplicated one repeated picture. Full invoice route returned (3,400) and (2,200) and requested review. Supplier/date/code accuracy and Arabic supplier photos are unverified. |
| Installer | Extracted to a fresh directory, checked empty catalogue, no shop data or signing key, disabled access before activation, rejected malformed and expired license, accepted one-day signed test license. Repeated API, browser and sync checks on that copy. Only E5 and tokenizer remained in runtime/ai. |

## Reproduce

Run only on a disposable local build with no real data. Start server.py --test and activate the test copy if applicable. Set up the Python runtime dependencies, Node playwright-core and Chrome. Run qa3.py first, then accept3.py, bench3.py, qa3.cjs, field3.cjs, sale3.cjs and transfer3.cjs in that order. The suite resets synthetic inventory and makes real writes to the disposable service. Start with a fresh test data folder for each run. ocr3.py takes a fixture folder containing demo.pdf and invoice.png. Those external synthetic fixtures are not part of the public code payload.

## Not verified

Native Android or iOS, Safari trust and persistence, actual Wi-Fi/Hotspot changes, lost-device handling in the field, simultaneous clients on one Windows account, clean Windows without Internet, low-memory performance, independent regression corpus, real invoices, external penetration review, certificate renewal in deployed devices, update signing and disaster recovery after power loss.
