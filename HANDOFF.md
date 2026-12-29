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
