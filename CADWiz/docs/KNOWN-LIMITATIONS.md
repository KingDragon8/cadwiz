# CADWiz 1.0 -- capabilities and limitations

This lists features that are unavailable or supported only in part in CADWiz
1.0. The live issue list, with planned improvements, is at
https://cadwiz.app/feedback/status.

## Where it runs

- **Windows** is the most tested: CADWiz is used daily there with the latest FreeCAD 1.1 (1.1.4 today)
  and Claude Desktop.
- **macOS and Linux** have native installation and connector routes for Linux x64,
  Apple Silicon and Intel Macs. See the download page for environment-specific
  validation and limitations; platform checks do not prove every OS version.
- **FreeCAD 1.1 or newer** is needed; it is tested with the latest release (1.1.4
  today, and 1.1.3). Older versions are not supported.

## What you need

- **One supported assistant, your choice:** Claude Desktop, Codex Desktop or
  independent Codex CLI, using your own account. Choose
  at the top of the CADWiz panel. CADWiz itself makes no paid calls.
- The bundled helper includes its reviewed MCP dependencies. Ordinary connector
  setup does not need package downloads into FreeCAD's Python.
- **Optional:** Blender and PyMeshLab, for some mesh jobs (repairing a downloaded
  model, swapping a piece of a figurine). Without them those tools say so.

## What it does not do yet

- **In the ChatGPT desktop app**, CADWiz's tools are proven in its Codex (agent)
  conversations. Whether its plain chats can use local tools like CADWiz depends
  on the app's version; if a chat says it can't see CADWiz, start a Codex
  conversation in the same app.
- **FEM (stress analysis), CAM (tool paths), architecture, surface modelling and
  full assembly tools** are out of scope until "CADWiz 2.0". Technical drawings
  are in (the Drawing button).
- **Organic shapes** (figurines, sculpted bodies) are handled as meshes, with
  fewer ways to edit them than engineered parts.
- **Pictures of designs** are real examples your assistant finds on the web, or rough
  sketches; CADWiz does not make photo-real pictures.
- **Big models** can take a while to rebuild; FreeCAD's window stays usable and
  Cancel works, but a very large model may take minutes.

## Safety, in one paragraph

The FreeCAD code Claude writes runs in a sandbox: a separate FreeCAD without a
window, no network, no programs, files only in the project folder, with time and
memory limits. Your file is backed up beside itself before the first change, every
change is a complete saved version you can go back to, and CADWiz never deletes
your files. Nothing is sent anywhere unless you ask: the only network calls are
listed in `config/egress_allowlist.toml`.

## Design buttons and optional connections

After showing concepts, the assistant uses wait_for_design_action within its
active conversation. Selection returns a numbered choice; Make it 3D returns a
separate build request. A closed, cancelled or disconnected conversation cannot
receive unsolicited turns. Waits are bounded; connector receipt is not model
execution or verified geometry. The normal protected build tools still apply.

Optional API enrollment stores credentials securely and checks access. Direct
API-driven CAD generation and automatic provider switching are not enabled.
Windows publisher signing is not configured; SmartScreen can warn about the
unsigned installer. Keep security protections enabled. An unknown-publisher
warning does not establish safety.
