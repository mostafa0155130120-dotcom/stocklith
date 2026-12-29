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
