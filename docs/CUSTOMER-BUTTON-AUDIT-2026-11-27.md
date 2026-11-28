# Customer button and link audit

Scope: current release-UI working tree, based on 0.9.8; not a published 1.0 artifact.

## Results

- 147 native Qt button cases: 135 exercised, 12 initially disabled, zero Qt handler exceptions.
- Disabled-at-start PDF, Make it 3D, Restore and Compare controls were subsequently exercised with drawing, selected-concept and saved-version fixtures. Seven API-access status indicators and credential-dependent Verify connection remain intentionally disabled without verified credentials.
- Covered all five primary pages, header/navigation, tool controls, assistant-route choices, Help report preparation/preview/send/cancel, guided-learning choices, and all four advanced-connection Copy fields.
- Produced and checked an actual PDF signature. Selected-concept confirmation recorded the intended design. Restore decline requested no restore; acceptance requested version 1 of the disposable ButtonAudit document.
- Support Send reached the confirmed delivery boundary, intercepted locally; nothing was transmitted. Email button targets support@cadwiz.app. Clipboard learning and manual-settings contents were asserted.
- All 20 public web destinations returned HTTP 200, including redirects. Account pages appropriately redirected to sign-in where required. This checks reachability, not account provisioning, service availability after login, or inbox delivery.
- 50 focused learning, onboarding, Help Desk, panel, and installation recovery regression tests passed. Pytest reported a Windows permission warning during temporary-directory cleanup after the passing tests.
- Ruff, Git diff whitespace checks, installed-source hash comparison and lesson sync check passed.

## Correction

Repair CADWiz hardcoded a 0.9.5 ZIP recommendation. It now uses CADWIZ_VERSION, and the corrected file is copied to the installed add-on. An already-open panel may retain the prior method until its next UI reload or FreeCAD launch.

## Limits

These are production handlers running in an isolated native Qt/FreeCAD Python process with a disposable model and temporary settings. GUI/view services are fixtures; CAD commands, subprocesses, external openings and support delivery are intercepted. No owner model, real assistant configuration, account or email was changed. A handler reaching its intended boundary is not proof that a remote backend or assistant successfully completes the action.

Actual signed-in assistant connection, real support response/delivery, clean-install startup, and exact packaged 1.0 platform qualification remain separate release checks. No download artifact or website was published.

Raw evidence and repeatable scripts: C:/AI-FreeCAD/.support-state/button-audit/native-button-audit.json, link-audit.json, and ../audit_customer_buttons.py, ../check_button_links.py.
