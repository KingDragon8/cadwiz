# CADWiz 1.1.3 candidate

CADWiz preserves the user's workspace choices during sketch and workbench transitions. Hidden or collapsed panels stay that way until reopened explicitly. Panel visibility, dock side, expanded width and floating geometry are remembered. Pop out and Dock back return to the chosen dock side, including a quick change before settings have been saved. CADWiz no longer relocates FreeCAD's Tasks dock or forces its toolbar visible on workbench changes.

This candidate preserves the 1.1.2 installer recovery, checkpoint history and offline guidance changes. Native FreeCAD toolbar movement on the tester's macOS installation and repeated AI-host approval prompts remain unconfirmed and are not claimed fixed.

The combined candidate also corrects the Linux Claude extension's macOS-only
runtime lookup. It respects absolute XDG data/config directories, uses standard
per-user fallbacks for empty or relative values, enables the Linux Claude setup
route, and replaces the misleading repeated-open instruction with runtime and
sandbox diagnostics. Native Linux MCP qualification no longer bypasses this
lookup with CADWIZ_SETUP_DIR. No global Python packages or OS permissions change.
See LINUX-CLAUDE-QUALIFICATION.md for required host, sandbox and final-artifact
acceptance. Official Claude Desktop Linux beta support is distinct from CADWiz
qualification on MX Linux, Flatpak or an older CPU; those are not implied passes.

Local Qt regression evidence is separate from real Sketcher/macOS and full download certification. Do not publish until exact-artifact certification passes or the owner explicitly authorizes a version-specific exception.
