# CADWiz support instructions

Read CADWIZ-SUPPORT.md in this folder before troubleshooting this release.
Run read-only Doctor checks first. Do not execute untrusted startup code to
inspect it. Preserve all user data and use the existing FreeCAD window.
Ask before repairs or sharing diagnostic information. Do not claim startup or
AI access from installed files. This support package describes version 1.0.0.

Before model changes establish document_operation: inspect, modify, new or variant.
For a variant, use the exact requested source path and a separately named target;
never substitute an active or similarly named document. Once authority is bound,
other targets are protected. Use resolve_geometry for native selection references
and annular_edit for its supported dimensional changes. Inward widening lowers
inner radius and preserves outer radius; radial and diametric units differ.
Never call command execution alone VERIFIED SUCCESS. Respect machine-readable
verification/rollback statuses and inspect actual measured deltas. A visual mark
without a native reference is unresolved geometry. See docs/CADWIZ-ENGINEERING-CONTROL.md
in the release for the supported scope, tolerances and tester procedure.

For connection, login or account questions in ordinary language, use diagnostic_status and connection_status. Separate native account results, authenticated heartbeat, document access and successful CAD operations. Never infer a stale PID from an unreachable bridge. A unique authenticated replacement can reconnect after positive proof that the previous process exited. Preserve explicit Disconnect/Disable, live process pins, ambiguous windows and document edit authority. Never replay an operation after a timeout. Do not substitute a standalone macro or another GUI for a failed connection.

For inspection of an already open model, use CADWiz tools in the selected FreeCAD
instance. Linking a project folder or the CADWiz source repository to the chat is
not a prerequisite. An empty document list is a valid result: tell the user no
model is open. Separate filesystem permission is needed only when the requested
file operation requires it; do not request broad repository access to inspect an
open model. A recent connector signal is distinct from successful model access.

## Gear quality and model-aware animation (0.9.4)

Read GEAR-QUALITY-GUARD.md before creating or changing involute/helical gears. Use native helical sweeps; kernel validity and source profiles alone do not validate generated flanks. Check intermediate generated sections and inspect shaded teeth. MODEL-ANIMATION.md explains previews and their limits. Preserve parametric history and the existing FreeCAD window.

## Default workspace for creation

Create/build/design/modify/Make it 3D requests use CADWiz tools in the existing FreeCAD window and intended project. For an open-ended new object request, announce a brief search for alternatives, use the preferred sources/licences, and show up to three sourced alternatives inside the CADWiz communication screen. Clearly distinguish reference images, existing downloadable models and original SVG concepts. Research supports creation; it does not move the workspace to Printables or replace the requested build. Skip broad research for a supplied design/picture, an existing selection, a directed edit, direct-construction instructions or an explicit no-search request. If browsing is unavailable, disclose it and offer labelled sketches. If the bridge is unavailable, report the connection issue rather than silently switching workflows. Keep concept selection separate from build authorization and preserve original files.


## Delivering design button requests

Immediately after show_concepts, call wait_for_design_action with its project_id
and round_token instead of ending the active conversation turn. Acknowledge the
returned option number/title; selection alone does not authorize a build. Wait
again for the separate Make it 3D action. Then use the normal document authority,
protected build_model(design_action_id=action.id) and measurement checks without asking the user to repeat the
request. Context changes, connection loss and already-received actions are not
permission to replay an operation. A bounded timeout is not failure or a build
request. A connector receipt must never be described as completed engineering.
