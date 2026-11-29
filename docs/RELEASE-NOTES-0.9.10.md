# CADWiz 0.9.10 — native-model reliability

Existing native FreeCAD models can retain their own feature history and actual
editability level during modifications. Unconstrained native sketches are no
longer classified as missing history. A legacy edit does not have to become a
new E3 design before it can be accepted; new designs retain the stronger E3
requirement. Save/reopen, validity, existing native features and previously
constrained sketches remain protected.

Generic native edits reject loss of curved sketch geometry, including an arc
silently replaced by a chord. Inspection reports sketch geometry, curve radii,
endpoints and constraint state so the assistant can work from the real model.
These guards supplement task-specific dimensional and functional verification;
they are not a guarantee that every engineering requirement has been inferred.

Large saved patterns and literal requested pattern growth receive a bounded
complexity allowance, up to 600 seconds per worker. Real calculation stages are
reported. Timeouts and explicit cancellation terminate and reap the worker;
queued work is not replayed. Worker timeout and exit errors are distinguished
from assistant connection failures. Detailed opening sections on complex models
are explicitly deferred to the section tool rather than blocking ordinary
inspection or claiming that no opening exists.

Setup now separates Disconnect AI, Disable CADWiz and Cancel operation.
Disconnect keeps local functions available without rewriting MCP settings.
Disable persists across restarts, stops the bridge and polling, and leaves a
local Enable control. Re-enabling does not silently reconnect the assistant.
The existing backup-based connection undo remains a separate settings action.

This line also includes the deferred communication-screen, visible Learn
handoff, founder reliability and installation recovery corrections prepared in
the preceding unpublished candidate. Release availability is determined by the
download page, not by the presence of this document or a passing unit suite.

Publication requires the exact-artifact software release certificate and owner
authorization. The owner exception for version 0.9.6 does not authorize an
uncertified 0.9.10 download. Native fixture checks, real user-file reproduction,
and genuine download/installation/security evidence remain distinct.
