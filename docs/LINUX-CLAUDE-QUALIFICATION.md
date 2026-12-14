# Linux Claude connection — combined 1.1.3 candidate

This candidate includes the unreleased 1.1.3 workspace persistence fixes. It is
not a separate public patch and is not yet certified for publication.

The extension now uses `$XDG_DATA_HOME/CADWiz`, falling back to
`~/.local/share/CADWiz`. Empty or relative XDG values are ignored. Python setup
uses the same rule. Legacy Claude migration checks the per-user XDG config
directory, with existing backup/undo safeguards. Windows and macOS keep their
existing locations. Nothing requests root access, relaxes sandbox permissions,
changes the user's global Python, or installs/downgrades NumPy.

The candidate extension declares Linux and AI Wiz Setup offers Claude Desktop.
Anthropic documents its official Linux beta for Ubuntu 22.04+ and Debian 12+,
x64/arm64. This is a host prerequisite, not proof that CADWiz supports every
Linux distribution or FreeCAD package. Source checked 2026-12-14:
https://support.claude.com/en/articles/10065433-install-claude-desktop

## Required evidence before release

- Real extension install in official Linux Claude Desktop, normal security and
  a standard user; bind evidence to the final MCPB and FreeCAD add-on hashes.
- No `CADWIZ_SETUP_DIR` bypass. Test default/custom absolute XDG directories,
  spaces, missing/empty/relative XDG, unreadable/stale runtime and restart.
- Native FreeCAD Python MCP initialize/tools-list and successful CAD operation
  in the same GUI, preserving open work. Native CI now uses Linux's real XDG
  path for this handshake rather than its former setup-directory override.
- Separately exercise distribution, AppImage and Flatpak routes if advertised.
  A Flatpak-internal `/app` interpreter is not automatically host executable;
  its data directory may differ from the assistant's. Keep unsupported routes
  explicit. Do not solve this with broad filesystem or sandbox grants.
- CPU/NumPy baseline compatibility needs actual build/CPU evidence. An iMac's
  year and an AI explanation screenshot are insufficient.
- Addon Manager install/initialize, failed repository lookup, unavailable
  branch, partial recovery and preservation of an existing install.
- All mandatory certificate scenarios for the advertised matrix. Path tests
  and green CI are not full certification.

Neil's confirmation is separate customer acceptance. After we provide the
verified combined build, ask him to confirm CADWiz/FreeCAD versions, package
type, assistant version and first successful operation. Repeated reboots and
an install-success dialog are not proof that the CAD connection is ready.
