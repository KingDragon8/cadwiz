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

## Flatpak connectivity follow-up candidate

For the official `org.freecad.FreeCAD` Flatpak, the host MCP connector and
sandbox workbench use the app's private XDG data directory under
`~/.var/app/org.freecad.FreeCAD/data/CADWiz/plugin`. The host route requires
explicit selection from the FreeCAD panel followed by the copied host-terminal
command from a separately extracted trusted CADWiz release on the host (a
compatible host Python 3.11 is required). Host code is never loaded from the
sandbox-writable add-on folder. For Claude, install the
displayed MCPB from Settings > Extensions. For Codex, the host setup edits
only CADWiz's owned configuration, with backup and undo.

No permissions are added, no host command is spawned from the sandbox, and no
sandbox interpreter is configured as a host command. The existing loopback
network permission must allow the authenticated bridge; otherwise setup stops
with no changes. The host/sandbox mode is separate from conventional FreeCAD.
Because sandbox PIDs are not host process identities, closing/reopening requires
explicit Connect in that FreeCAD window. No fallback to a different window,
native installation or PID-based recovery is permitted. Existing native state
directories are unchanged.

Native CI `flatpak-native.yml` installs the real FreeCAD package, reduces the
package's filesystem permissions for the test invocation, exercises the host MCP
handshake, a real measured native edit, save, restart and explicit reselection,
and checks that stored sandbox overrides are unchanged. Local unit and loopback
fixtures only verify the logic. Native CI evidence and interactive official
Claude/Codex account acceptance remain required; do not advertise Flatpak support
or publish until this exact candidate is qualified.
