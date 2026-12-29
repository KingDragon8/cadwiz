# CADWiz 1.1.4 source candidate — installation reconciliation

Not certified or published. Based on released v1.1.3 (ec72112).
Neil reported a versioned manual ZIP beside the Addon Manager's nested copy.
Doctor detected two candidates but the repair installer only selected the
unversioned folder. The versioned copy survived repair.

- Doctor and Unix installer share bounded layout/name recognition. A versioned
  folder requires package identity or CADWiz startup signature plus the actual
  workbench module; an unverified or linked candidate stops repair.
- Repair stages verified files outside Mod, preserves recognized installations
  and their contained user files, verifies one canonical installation, and
  supports rollback to both original names. Unknown folders and Addon Manager's
  manifest.json are preserved. Startup warns without moving files.
- Windows Setup recognizes nested workbenches, backs up positively identified
  versioned duplicates in the existing transaction, records their original paths
  and hashes, and restores them if setup fails. Ambiguous legacy duplicates
  still require support. Windows successful recovery copies are retained for
  support-assisted restoration, not automatically reactivated by uninstall.
- Check Installation displays actual loaded source and version locally. The
  install guide uses one route, not both; AI Wiz Setup is separate.
- Regression fixtures cover the reported layouts, unrelated folders, unverified
  names, links, failure rollback, and Windows duplicates. Native Mac and Windows
  acceptance scripts include the new scenario. The bridge test now uses the
  real host OS rather than changing Python's process-wide platform.

Source checks do not establish native FreeCAD GUI startup, desktop assistant
enrollment, download certification, or Neil's physical machine acceptance.
Publish only after the mandatory exact-artifact certification and owner approval.

## Founder early-release exception — 2026-12-16

Steve Gregerson explicitly authorized a public early-release maintenance update
for version 1.1.4 before native Mac, Windows and Linux qualification and full
download certification finish. This is a version-specific exception, not a
passing certificate or a change to the general release policy. Local checks:
584 passed, 14 skipped; Windows filesystem fault matrix 47 passed. Native
workflows remain pending. The ZIP and Claude extension were built and checked
locally; the Windows Setup executable is not yet available. Do not describe
unbuilt or untested artifacts as available/certified. Keep 1.1.3 downloads
available and continue native qualification. Owner also explicitly authorized
the DCO sign-off for this patch.
