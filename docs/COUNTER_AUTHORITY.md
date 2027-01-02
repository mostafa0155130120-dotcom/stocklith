# ADR 002 · One inventory writer per linked shop

Accepted by the owner on 2 January 2027. Supersedes the two-writer lab design and the proposed periodic offline expiry. Only synthetic test enrollments are supported.

One activated counter commits stock. A web user confirms an intent, the authenticated Windows worker checks current authority and submits eligible requests to the existing local order service. A pending request has no receipt and contributes nothing to stock or turnover. Retrying the same request cannot debit again. Account revocation before execution blocks new approval. A previously committed result still needs reconciliation. Offline local login and posting may continue without a cloud renewal.

Unconverted workspaces retain their legacy implementation. Linking is explicit and serialized under the shop lock. A stopped or revoked writer never transfers authority back to web. Reject unsupported operations, old writer generations, multi-site conversion and unverified historical refunds. No live enrollment, automatic failover, or automatic opening balance merge.

## Baseline matrix

| Surface | API and storage | Evidence and remaining gate |
| --- | --- | --- |
| Desktop basket and reprint | local orders.prepare/commit/receipt, records part/log/bill | staged F2/F8 and duplicate tests, physical printer pending |
| Mobile field journal | LAN sync, encrypted IndexedDB and local records | synthetic reload, real phones pending |
| Web stock and sale | /v1/products, /v1/commands, balances/events | browser receipt, last-unit regression |
| Imports | /v1/preview, /v1/imports, imports.review, category_feedback | save/reload and approve, background parsing pending |
| Staff and devices | /v1/login, /v1/team, users/sessions/devices | role and revocation tests, Windows provisioning pending |
| Reports, chat, movements | /v1/summary, /v1/ask, /v1/events, events and memory | catalogue grounding and returns, physical review pending |
| Sync | /v1/sync, records, edge_state and sync_conflicts | real loopback transport, device replacement pending |
| Recovery | pg_dump/pg_restore, local encrypted recovery kit | substitute Linux cluster, real Windows recovery pending |

## Reproduction

Use HYBRID.md with disposable data. On 7c2e83e posting a sale after requesting counter authority returned HTTP 200, posted 1250 piastres and changed the only unit from 1 to 0 on the web without consulting the isolated counter. The test now requires 202 and no ledger activity before the journal arrives. An existing legacy pair is not consent to transfer authority. Preserve the original shop folder and activation.

Rollback before linking can discard a disposable copy. After linking, freeze web writes and preserve both journals, pending requests and generation. Reconcile by command, line, revision and piastres before replacing a writer. Never point an old cloud build without authority checks at a linked database.
