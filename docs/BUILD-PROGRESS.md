# Pending build progress feedback

Owner request, 2026-11-28: show visible activity in both the communication screen
and the native FreeCAD view during a 3D build, instead of a dead screen.

## Implemented locally

- Make it 3D switches to the model screen and shows **Waiting for your assistant**
  immediately. This records intent; it does not claim the assistant received it.
- Once a modeling tool executes through the GUI bridge, show **Working in
  FreeCAD**, animated dots and elapsed time in both display locations.
- Keep the existing model visible underneath. Overlays do not accept mouse input,
  change CAD geometry, activate documents or switch the native camera.
- Show an operation-finished notice without claiming geometric verification.
  A failed operation shows a failure notice. Notices clear after ten seconds.
- An unrelated read-only call cannot overwrite the last modeling outcome.
- If the assistant has not started after 45 seconds, the waiting message directs
  the user back to its chat. No false build percentage or assistant acknowledgement is synthesized. A rough
  remaining-time range is shown only when sufficient repeat-operation timings exist.
- Switching projects clears a pending local wait. The native overlay is a Qt
  child of the existing MDI workspace; no extra FreeCAD GUI is started.

## Limits and qualification

CADWiz cannot observe Claude's internal reasoning before it receives a request.
The immediate waiting indicator starts from the local Make it 3D button; direct
chat-only requests first become visible when a modeling call reaches CADWiz.
Automatic button-to-assistant turn delivery remains a separate pending task.

Animation requires the GUI event loop to run. Existing headless geometry workers
pump the GUI while waiting; real long-operation checks must demonstrate that the
indicator remains responsive rather than merely appearing before a frozen call.
Direct session calls outside the bridge do not have this bridge lifecycle feed.
An older surviving bridge without the new activity fields does not prove an
active operation. Normal installation requires FreeCAD closed; qualify the new
backend in a clean startup, and test any supported in-process upgrade separately.

Local evidence:

- tests/test_build_progress.py: waiting versus actual work, delayed handoff,
  project changes, old outcomes, failure/cleanup and bridge lifecycle.
- .support-state/check_build_progress.py in the owner workspace: actual Qt
  labels in a disposable MDI fixture and communication canvas, animated text,
  elapsed time, mouse transparency, failure notice and cleanup.

The Qt fixture is not proof of the real Coin/OpenGL viewport or a live assistant
session. Before release certification, test both overlays in native FreeCAD on
every supported platform: empty and populated views, a slow real build, success,
verification failure, disconnected assistant, project switch, collapse/expand,
document switch, window resizing and closing/reopening the panel. Preserve GUI
PID continuity and existing documents. Confirm that captures of the model remain
actual geometry and no overlay is mistaken for generated model content.

These changes are unpublished and remain under the owner's next-push hold and
mandatory full download release-certification requirement.

## Historical estimates and activity bars

Both overlays now include a blue progress bar. It is indeterminate during waiting
and work: historical runtime is not a measurement of completed geometry, so the
bar does not fabricate a percentage. It fills only on an actual successful tool
completion and remains unfilled on failure.

For a matching operation fingerprint with at least five successful timings on
this machine, a stable history can supply a rough remaining-time range. Fingerprints
include tool, arguments, OS and CADWiz version. Different requests have no estimate.
If durations differ by more than a factor of three, no estimate is shown. The
range is padded around observed durations; it is an approximate heuristic, not a
statistical guarantee. If the operation exceeds the range, show Taking longer
than similar previous operations rather than a countdown stuck at zero.

The local build-timings.json stores only opaque hashes, durations and deduplication
IDs, bounded to 200 request fingerprints and 20 samples each. No model code, names,
paths or account data are stored by this timing feature. Failed or invalid samples
are ignored, unreadable history is preserved, and history write failures must not
block a build. Panel reloads do not count one operation repeatedly.

Local tests cover insufficient/different/variable histories, persistence and
operation deduplication, invalid samples, preserved corrupt history, and rendered
progress bars/remaining-time/overrun/completion behavior in both Qt overlays.
Actual native FreeCAD/assistant/platform certification remains pending.
