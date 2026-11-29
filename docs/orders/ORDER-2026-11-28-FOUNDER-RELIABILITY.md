# ORDER-2026-11-28-FOUNDER-RELIABILITY

Owner: Steve Gregerson. One integrated work order; opened 2026-11-28.
Status: IMPLEMENTED LOCALLY; release qualification INCOMPLETE. Owner subsequently requested bundling and publishing as 0.9.6 after validation. Publication remains conditional on certification.

## Acceptance ledger

| Item | Required outcome | Status |
|---|---|---|
| A1 | Do not reset a token on read; preserve typed fields | Local regression PASS: no reset on read; in-flight lock and pre-validation token preservation; inputs unchanged on errors |
| A2 | Handle token expiry and challenge errors | Local regression PASS: expiry/error clears token, explains next action and disables submit |
| A3 | Gate submit on a completed challenge | Local regression PASS: initial static markup and widget lifecycle gate submit |
| A4 | Distinguish missing/expired/invalid/config/network/rate/email failures | Local regression PASS: missing, expired/duplicate, invalid, secret configuration, provider/transport, rate-limit and email failures distinguished |
| A5 | Scanner-safe GET confirmation, POST-only redemption; inspect founder events | Existing protection preserved: repeated GETs do not consume; POST consumes once. Button renamed Finish signing in. No link records for corrected Yahoo address; scanner hypothesis NOT established. Live mailbox test PENDING |
| A6 | Apply shared lifecycle to sign-in, post and reply | Local regression PASS: sign-in, posts and replies share guarded submission/reset lifecycle |
| B1 | Inspect empty draft without KeyError | Before regression FAIL; after PASS; actual FreeCAD 1.1.3 headless session/worker PASS |
| B2 | Measure openings independently of hollow heuristic | Before regression FAIL; after PASS; real 52 mm section fixture PASS. Dense estimate now unknown, not solid throughout. Founder laptop model NOT AVAILABLE |
| B3 | Report volume-only changes with correct units | Before regression FAIL; after PASS: 26.9 to 24.9 cm³ reported correctly |
| B4 | Visible activity for long builds AND renders | Render omission reproduced FAIL; after PASS; build/render lifecycle and local progress fixtures pass. Native GUI/assistant end-to-end qualification PENDING |
| B5 | Return bounded stdout without raising a fake exception | Before regression FAIL; after PASS; actual sandboxed worker output returned on failure and success; bounded/restored output tested |
| B6 | Reuse only the same failed, provably empty new draft | Before regression FAIL; after PASS; actual rejected-draft retry succeeds in one headless document. Other names, nonempty drafts and external file edits remain blocked |

Every item requires a regression that fails against pre-fix source where a defect exists. Existing correct behavior gets a preservation test rather than a fabricated pre-fix failure. Live Outlook-inbox completion is a separate required acceptance case, not replaceable with mocked mail. The exact founder failure and scanner hypothesis are not established by source inspection alone.

Publication remains under the owner next-push hold; downloadable software additionally requires the mandatory exact-artifact certification. Existing public files remain untouched.

## Evidence and release constraints

- Before B regressions: C:/AI-FreeCAD/.support-state/founder-before.xml (6 failed, 1 protected-target guard passed).
- Before A regressions: feedback-before-tests.txt and feedback-errors-before.txt in the same folder; new lifecycle/error tests fail against previous committed source.
- Focused website regression: 26 passed. Final website suite: 162 passed, zero skipped. The former migration skip is replaced with the pinned genuine pre-forum schema fixture from 0e66ff8^.
- Native section evidence: founder-native/native-opening-proof.json (legacy false estimate bypass) and native final session proof (current unknown estimate); actual founder model is not substituted with this fixture.
- Native session evidence: founder-native/final-096/session-proof.json. Owner GUI PID18904 remains unchanged; these tests do not qualify native GUI behavior.
- Installer fault fixtures: founder-installer-matrix/summary.json, 44 passed, zero skipped; its explicitly untested physical/OS/security cases remain untested.
- Cloudflare widget domain and public site key match cadwiz.app. Production secret exists but is opaque; preview has no verification secret. Secret correctness cannot be claimed from metadata.
- Live Yahoo form showed Cloudflare Success with the authorized address and Steve. Browser submission confirmation remains pending under computer-use policy; no sign-in email or successful account session has been observed.
- Automatic approval review rejected acquiring/installing the compiler, reason only blocked by policy. No existing ISCC.exe or local VM runner was found. Windows Setup build and complete real-platform certification are therefore incomplete.
- No website deployment, GitHub push, release publication, or existing-download replacement has occurred for this order.
