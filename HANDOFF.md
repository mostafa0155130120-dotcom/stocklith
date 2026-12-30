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
