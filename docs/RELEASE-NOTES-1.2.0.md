# CADWiz 1.2.0

**After updating, press Turn on AI connection once.** With Claude Desktop, also let it install the updated CADWiz
extension when it asks; the extension and the add-on must be the same version. Your models, saved versions and
preferences are kept.

## What changes for you

- **You decide when your AI app is let in.** The connection is off until you press **Turn on AI connection**. CADWiz
  remembers your choice. While it is on, one line in the panel says that your AI can run code on this computer.
- **Fewer approvals that matter less.** Changing a size is now separate from running code, so you can choose Always allow
  for looking, measuring and resizing and still be asked before any code runs. The AI is told to send a whole part as one
  build. Setup explains which is which.
- **A much smaller download.** The add-on needs no other Python package, so none are included.

- **Duplicate copies are cleaned up.** If CADWiz was installed twice (a ZIP copy beside the Addon Manager's), Check
  Installation says so and the installer moves both, whole, to the backup folder. This is the fix prepared as 1.1.4,
  which was not released.

## For developers and reviewers

- The MCP connector uses only Python's standard library (`mcp_stdio.py`). The bundled wheels, and the vendored
  freecad-robust-mcp and freecad-ai code, are removed. Unused modules built on them are removed too.
- `edit_object` no longer takes `script`; code edits use the new tool `edit_shape`. Every tool declares whether it is
  read-only and has a plain title.
- The local connection refuses any request with an `Origin` header or a `Host` other than its own address, limits request
  size, and uses a new token each time it starts. Nothing listens while the connection is off.
- The add-on uses FreeCAD's namespaced layout, `freecad/CADWiz`, with relative imports. It no longer changes `sys.path`,
  and no longer replaces `urllib.request.urlopen` inside FreeCAD.
- The installers move an older installation, whole, to the backup folder outside `Mod` before installing.

## Not included

CAM, FEM and assemblies are not supported. Windows files are not signed by a publisher certificate.
