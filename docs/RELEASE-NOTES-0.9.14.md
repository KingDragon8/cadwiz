# CADWiz 0.9.14 beta — per-part editability and native handoffs

Skips 0.9.13. Version 1.0 remains held. Builds on published 0.9.12.

- Inspection distinguishes each native body, imported mesh, fixed shape, broken
  dependency chain, custom feature and linked reference. Available controls are
  listed without claiming that untested controls work. A mesh cannot borrow a
  different part's dimensions in a targeted parameter edit.
- History preservation follows the final body through its executing features.
  Retaining abandoned sketches/pads behind a fixed copied Shape does not count.
  Existing connected dimension controls are protected against silent removal.
- A Creating link and Setup action prepare a separate native handoff copy and
  show per-part editing instructions, failed/unperformed checks and SHA256.
- Native FCStd exports automatically include JSON evidence and text instructions
  bound to the actual exported file. GUI-saved presentation/resources are retained
  when available. Repeated native exports use a new name rather than overwriting
  an earlier checked handoff. Ordinary Save does not imply handoff verification.
- Real parameter probes preserve units, test downstream geometry and unrelated
  parts, discard every trial and verify restoration. Users can request exact
  controls; default sampling is bounded to twelve trials. Missing controls do not
  silently fall back to a different passing trial. No whole-assembly E3 claim is
  inferred from partial results.
- Health/export work reports actual activity and calculation stages with a hard
  execution ceiling. Original models and existing GUI windows are preserved.
- Restarting FreeCAD automatically reconnects to a single authenticated replacement
  after the old process has exited. The assistant's first inspection needs no
  Connect click, including when its own client has also restarted. Explicit
  Disconnect/Disable and PID pins remain respected; ambiguous windows or a
  temporarily unreachable running process need explicit selection. Recovery never
  replays a submitted edit or transfers the old process's editing authorization.
  Errors expose a clear recovery action for the assistant to explain.
- Unchanged-part verification includes global component placement as well as
  geometry, so moving an imported mesh cannot be mistaken for an unchanged part.

This does not reconstruct all imported models automatically, repair customer
parts without an agreed design change, certify physical performance or prove
all possible edits. The supplied old Neil assembly contains imported pulley
meshes; the later complete assembly also exposes a pre-existing Sketch002 error
in its original stand. Those customer files were inspected without changing
their bytes; software reports the limitation rather than claiming it repaired.

Automatic concept/Make it 3D assistant-turn delivery and Scan remain excluded.
The full release certification policy still applies to 0.9.14. The explicit
uncertified-test exception for 0.9.12 does not automatically authorize 0.9.14.
Windows remains unsigned. Do not label a partially tested build certified.
