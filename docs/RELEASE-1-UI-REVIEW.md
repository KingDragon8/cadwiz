# Customer interface review — 2026-11-27

The owner excluded SCANWiz from 1.0 and requested the agreed Help & Support interface.
This working branch is based on validated 0.9.8 source 56b870f. It is not yet a versioned,
packaged, or published 1.0 release. Do not reuse the old release ZIP/checksums as proof
that these changed UI bytes passed the hosted/native distribution checks.

Customer changes:
- Five primary tabs: Creating, Printing, Setup, AIWiz, Help & Support.
- Retained Help choices: connected assistant, ideas, no-connector email, optional safe
  screenshot report preview, guided learning, website, and existing troubleshooting tools.
- Manual MCP settings move from the header to an explicitly advanced Setup control.
- Clipboard actions only copy; they do not rerun assistant setup or send a report.
- Connect/Undo use a real widget-backed flow layout so the connection action stays visible.
- Qt ampersands are escaped, and the shared help accepts the real QFrame details widget.

Local installation:
The prior installed addon and separate CADWizScanLocal startup companion were verified
on Seagate before replacement. The scan companion is preserved outside FreeCAD's Mod
scan path; all source development remains at C:/AI-FreeCAD. Models were not changed.
Only UI modules were refreshed in the existing GUI PID 18904. Its existing bridge and
backend session were preserved; this is not a clean startup qualification of the backend.
The live witness records before/after empty document sets, five tabs, Help selected,
Connect visible, and a 1858 x 1057 window. No second GUI was launched.

Before publishing:
MANDATORY 1.0 GATE — Show Codex correction (owner direction, 2026-11-28):
The final GitHub source and every download artifact containing the addon must
include src/integrations/cadwiz_plugin/freeze_compat.py and slim_panel.py's
freeze_frame call. Include tests/test_freeze_compat.py in the source regression
suite. Do not publish the older frozen 0.9.8 candidate as 1.0: it predates this fix.
Check the actual extracted release ZIP/installer addon bytes against the approved
GitHub commit, run the legacy-session and modern-session regression checks, and
click Show in native FreeCAD with numbered pointers. Read the frozen frame back
through shown_to_claude and verify that its marks and geometry_references arrive.
Exercise clean startup and UI refresh over a surviving older session; a fresh
fixture alone missed this defect. Missing fix bytes or failed frame delivery
blocks release approval. Rebuild and qualify the exact final artifacts after
integration; current local success is not proof that the published downloads
contain it. Evidence: LL-078 and Desk-Wiring-Trays/show-button-frame.json.

Version and build the 1.0 artifacts; test clean startup, upgrade, native assistant
connections and supported-platform UI using those exact artifacts; reconcile website
instructions and videos; obtain exact-candidate release approval. Publication hold remains.
No claim of active OASIS engineering automation or older-Mac remote-bridge compatibility.
No finished tutorial-video library was found in the inspected release source. Guided
learning is retained; connect the actual owner-produced videos when published.

## Mandatory Windows repair gate (2026-11-28)

The owner encountered `An existing or modified setup file was preserved` on a laptop. The prior hash guard treated replaceable setup helpers as irreplaceable user data and made stale/interrupted installations unrecoverable. Fixed-name regular manager files now have their observed hashes captured, are copied into the unique transaction backup and hash-verified before replacement, and are restored on later failure. Preferences and models are untouched; links, directories and unrelated shortcut conflicts still fail closed. Receipts expose recovery_backup and recovered_setup_files.

Regression coverage includes modified helpers, orphan helpers without a receipt, reinstall after uninstall, rollback after registration failure, and refusal to replace a directory. This source change is not present in the currently downloaded installer. Before 1.0 publication, rebuild and verify the installer payload, then run native fresh install and repair/upgrade on a separate Windows profile. The exact path in the owner laptop message is still needed to confirm this is a helper conflict rather than a shortcut conflict.

## Owner-authorized 0.9.9 publication

On 2026-11-28 the owner explicitly authorized publishing this repair as 0.9.9 to GitHub and the website download. The laptop conflict path was the Start Menu Uninstall CADWiz.lnk. Repair now recognizes the current windows_wizard.py and legacy uninstall/launch targets, preserves the old shortcut in a verified transaction backup, and replaces it. Native Windows acceptance reproduces a changed real WSH uninstall shortcut before upgrade. This scoped beta publication supersedes the publication hold for 0.9.9 only; it does not declare final 1.0 qualified.

## Deferred to next authorized push — 2026-11-28

Owner: remember the connection wording and folder-access guidance changes for the next push, not now. Include server.py, aiwiz.py and CADWiz/docs/AGENTS.md changes: inspect open models through CADWiz without requiring a linked repository; distinguish a detected connector from verified model access. 36 relevant local tests passed. Genuine assistant-session validation and full download certification remain required before publication. No immediate publication is authorized.

## Pending laptop workspace and plain-language model prompt — 2026-11-28

Owner asked for a larger communication screen with all annotation tools below it, and familiar examples when starting a model. Local changes move empty-state guidance inside the screen, retain a 280 px canvas minimum, pin the annotation toolbar and navigation outside the scrolled body, put Show on a separate toolbar row, and collapse connection details while creating. Collapse/expand and other-page visibility are retained. Flow minimum size no longer caches wrapped height from prior geometry. An isolated native Qt fixture with real Arial fonts passed panel widths 420/520/700 and verified every annotation button plus Show inside the visible panel. This does not update the laptop or certify a release.

The assistant instructions now suggest: What would you like to make? For example, a hook for your garage or an iPhone holder and charger. This applies only when the user has not already named the object; normal concept/design-question handling remains. The reported fan phrase was not found in bundled source and appears to be generated assistant wording. Instructions guide the assistant rather than guaranteeing verbatim output.

Keep these changes local for the next owner-authorized, fully certified push. Public 0.9.9 is unchanged. Native Mac acceptance and pointer GUI checks have been updated to the new guidance widget and pinned control bounds; fresh real-platform qualification is still required.

## Pending scrollbar visibility — 2026-11-28

Owner requested a wider, clearly blue scrollbar. Panel-scoped vertical scrollbars now use a 22 px track, #1565C0 button-blue handle, contrasting light-blue track, 48 px minimum handle height and darker hover/pressed state. Applies to CADWiz scroll areas, not the separate Claude application. Native Qt rendering verified actual width 22 and 2718 button-blue pixels; existing 420/520/700 px workspace visibility checks also passed. Kept local for the next fully certified, owner-authorized push.

## Requested concept-selection handoff — 2026-11-28

Owner observed that selecting one of three concept cards does not immediately produce a Claude acknowledgement, and wants a response such as You picked number three; let us keep going. Current ConceptsView.pick saves the project concept choice and updates its local rendering; concept_choice exposes round/card/title. It does not send a chat message or start a new assistant turn. Desired improvement: clear instant numbered/title confirmation in CADWiz; assistant reads and acknowledges the selected option before continuing on its next turn. Truly unsolicited assistant replies require a supported host-side notification/turn mechanism and end-to-end proof; do not label a saved choice as delivered or acknowledged by Claude. Selecting a concept must remain separate from authorization to build in 3D. This is a recorded request, not an implemented automatic delivery feature, and remains under the next-push/full-certification hold.

## Unified assistant handoff requirement — selection and Make it 3D

Owner direction, 2026-11-28: having to repeat Make it 3D in Claude after clicking the button is redundant. Treat concept selection and the explicit Make it 3D action as one assistant-handoff workstream. The build button is the user's explicit build request; selecting a concept alone remains insufficient authorization.

Current implementation persists make_3d_requested and waits for a subsequent assistant tool call; it does not start a chat turn. Requested behavior: deliver the exact project/round/card/title and build intent through a supported assistant-side mechanism, receive acknowledgement, and continue without duplicate user input. Display distinct truthful states: saved locally, waiting for assistant, acknowledged, working, or failed. Never show sent/started solely because a local flag was saved. Protect against duplicate delivery/builds, changed selections/projects, stale requests and disconnected assistants. Retrying a handoff must not blindly repeat a CAD operation.

This is a pending requirement, not an implemented automatic execution feature. Validate actual supported Claude/Codex host behavior before promising unsolicited replies or automatic turns; do not substitute hidden paid model calls, simulated acknowledgements, broad desktop input injection or silent CAD changes. Keep requests under the next-push hold and full release-certification gate. Current 0.9.9 still requires the next user message to Claude to consume the saved build request.

## Prerequisite assessment — missing FreeCAD (2026-11-28)

Owner asked what setup does if FreeCAD is absent and what best practice should be. Current Windows wizard searches Program Files and LocalAppData/Programs, accepts a selected FreeCAD.exe, verifies the adjacent runtime and probes FreeCAD compatibility. If discovery/selection fails, it stops with a message to install FreeCAD 1.1+ or Browse; it does not install FreeCAD, automatically resume or provide a dedicated download action. No discovery hit is not proof that a portable/custom installation is absent.

Recommended future flow, not implemented/approved as a bootstrapper here: clear prerequisite status; Download and install our tested FreeCAD release (recommended), Already installed/Browse and Check again actions; download from official release sources with pinned checksums; show the FreeCAD installer and its permission prompts; re-detect/probe on completion and continue CADWiz only after verification. Preserve existing versions and preferences; obtain consent before an upgrade. A cancelled/failed prerequisite must leave a retryable state, not a partial CADWiz installation. Linux distro/package-manager and macOS application-bundle routes need their own appropriate handoff.

The full release-certification matrix must include a truly clean OS with no FreeCAD, a supported installation, an unsupported version, portable/custom locations, multiple versions, cancelled prerequisite installation, bad checksum/interrupted download and offline recovery. Existing missing-path acceptance evidence alone does not establish the genuinely absent-FreeCAD guided-install experience. No current download has changed.

## Laptop qualification finding — Windows Firewall prompt for Claude

Owner reported Windows Firewall blocked some features of Claude on public/private networks while requesting 3D. Current CADWiz bridge and reconnect listeners bind only 127.0.0.1; Claude starts the CADWiz server via stdio. LAN/public inbound access is not part of the intended CADWiz architecture. The actual prompting executable/path and reason have not been verified on the laptop. Qualify clean Windows installs with the prompt denied as well as normal security controls enabled; verify actual read-only model access and protected build behavior, and record which application/listener prompted. Do not recommend disabling the firewall or blanket public/private inbound exceptions to make the test pass. This finding remains pending; no firewall rule or download was changed.

## Pending creation routing correction — 2026-11-28

Owner wants creation work performed in CADWiz rather than detouring to Printables. Found two bundled instructions directing web searches for concepts by default. Replaced both with an explicit CADWiz-first creation route, original SVG concepts inside the communication screen, and website searches only on an explicit request for existing models/references. Tool-based work stays in the existing FreeCAD instance/project; browsing is not a substitute for a completed model. A website detour does not establish the cause of the unresolved Windows Firewall prompt. Include a real assistant acceptance case: request an original phone case, show/select concepts in CADWiz, request 3D and verify actual model creation in the intended FreeCAD document, without an unsolicited model-website detour. These are local instruction changes, not proof of end-to-end assistant compliance or automatic button delivery. No current download changed.

## Owner clarification: research alternatives, keep the workspace in CADWiz

2026-11-28: this supersedes the earlier search-only-on-request restriction. For open-ended new requests (for example an elephant), announce research, find alternatives and present up to three sourced/licensed cards inside CADWiz. Then use the selected option and explicit build intent in the existing FreeCAD project. Do not repeat research for an already specified/selected design or directed edit, and respect no-search requests. Browsing is a supporting tool, not a replacement workspace or a finished model. Local instructions and support guidance updated; no push. End-to-end assistant validation remains required.

## Pending animated build feedback

See BUILD-PROGRESS.md. Native/communication overlays show waiting versus actual bridge operation, animated dots and elapsed time. Existing geometry remains visible; outcome notices are based on actual tool results, not assistant claims. Local state and Qt fixture checks passed; native Coin/OpenGL and live assistant qualification remain pending. Preserve the no-push hold.

## Pending runtime estimates and progress bars

Owner asked for a download-style progress indicator and predicted duration. Local overlays now include blue activity bars and use stable histories of at least five matching successful operations to show rough remaining-time ranges. Unknown/variable work remains indeterminate with elapsed time; geometry percentages are not guessed. Late operations get an overrun message; actual tool completion fills the bar. Timing metadata is machine-local, bounded, hashed and deduplicated across panel reloads. See BUILD-PROGRESS.md for limits and required real-platform checks. No current download changed.

## Laptop finding: Claude became unresponsive during modeling

Owner reported Claude stopped accepting input while testing the download. Laptop logs and the exact outstanding tool have not been collected, so cause is unconfirmed. Published 0.9.9 permits a 900-second connector/bridge wait; apparent chat waiting and a frozen application window must be distinguished. Restarting the assistant does not establish that an already-dispatched FreeCAD operation was cancelled. Recovery must preserve the existing FreeCAD session, inspect current job/model state read-only and prevent duplicate mutation replay before any retry. Add a real assistant disconnect/hang/restart during a model build to the mandatory certification scenarios. The pending local UI/progress changes have not been published to that laptop.
