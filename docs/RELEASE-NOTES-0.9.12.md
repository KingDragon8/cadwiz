# CADWiz 0.9.12 beta candidate

This candidate carries the completed corrections accumulated after public0.9.9,
including the native-model preservation and bounded-worker fixes in0.9.10.

- Claude's Node launcher explicitly forwards host streams to Python, addressing
  the reproduced embedded-host initialize stall. Actual Neil-Mac acceptance is
  pending; this is not a claim that every Claude installation is repaired.
- Connection status identifies the selected assistant and distinguishes a
  heartbeat from model access. Another client's signal cannot claim Claude is
  connected. Codex CLI identity separators are normalized.
- Generic recovery advice no longer assumes a Windows tray or promises that
  opening an app connects it within30seconds.
- The desktop guard leaves an oversized macOS zoomed window before resizing
  and runs after panel expansion, keeping controls within the usable desktop.
- Includes Show compatibility, native document protection, stdout/measurement
  corrections, Help & Support, Learn acknowledgement, communication-screen
  layout/scrollbars, build progress and installer/shortcut recovery from the
  preceding candidate line. Scan remains excluded.
- Website feedback routing was repaired separately in production; website and
  plugin versions are not proof of a successful sign-in/email round trip.

Automatic concept selection/Make it3D assistant-turn delivery remains unfinished
and is not included or advertised. This release does not provide automatic CAD
model creation through email support. Preserve existing models and settings.

Before public distribution, require exact-artifact certification and owner
approval. No earlier uncertified-test exception applies automatically to0.9.12.
Windows remains unsigned. A real Claude Desktop/Mac test is distinct from the
simulated embedded-host and native Python protocol tests.
