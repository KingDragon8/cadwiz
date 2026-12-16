# CADWiz 1.1.5 source candidate — Linux installation identity

Builds on the 1.1.4 installation reconciliation candidate. The following changes
protect systems with more than one FreeCAD installation:

- Linux installer probes all available candidate interpreters, de-duplicates
  canonical aliases, rejects ambiguity, and requires an explicit FREECAD_PY
  selection instead of choosing the first interpreter.
- Doctor inventories installed Debian packages, user/system Flatpak entries,
  and FreeCAD AppImages in a bounded set of common folders. It never executes
  a discovered AppImage. Version candidates are not native compatibility proof.
- Startup verifies the offline helper before recording a runtime. Records are
  separated by installation, FreeCAD profile and add-on path. A second
  installation does not replace the selected runtime or repair its assistant
  configuration. Explicit Connect selects the intended installation and window.
- A supported AppImage host Python must pass the bundled helper check independently
  of the ephemeral mount. A missing compatible host helper produces a diagnostic.
  Flatpak transport is not qualified: do not change sandbox permissions or
  automatically select a sandbox runtime.
- Authenticated bridge restart recovery does not silently switch between
  installation identities, even when the same document is open.
- Existing per-user bridge/state location is retained for backward compatibility;
  a migration of old bridge/state data to the XDG directory is not included.

## Required native qualification before public release

The Python and shell regression fixtures are not a native Linux test. Exercise
separately: APT FreeCAD 1.0 rejection and compatible 1.1 installation if
available; official AppImage with a compatible host Python and no host Python;
AppImage close/reopen; Flatpak isolation and safe diagnostic; APT + AppImage
installed concurrently with both windows open; duplicate add-on repair and
rollback; explicit Claude and Codex selection, full restart, first real model
inspection/edit, and no cross-window or cross-installation editing.
Do not advertise Flatpak AI transport as supported without a separately
qualified host/sandbox bridge and explicit permissions review.

Mac and Windows existing install, upgrade, rollback, connector and first-use
tests are required too. Exact download certification and owner authorization are
mandatory before public publication. The 1.1.4 early-release exception does not
apply to this release.
