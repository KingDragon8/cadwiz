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
