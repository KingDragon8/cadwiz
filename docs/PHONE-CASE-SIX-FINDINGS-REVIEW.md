# Review of the laptop phone-case findings

Owner requested explanation and a proposal, not implementation or publication.
Screenshot: codex-clipboard-1d16e3d1-82da-4ceb-95c5-fcb3492f2c4c.jpg.
The six findings concern runtime modeling, measurements, diagnostics and recovery
after installation. They are not evidence of six Windows installer failures.

## Evidence and proposed corrections

1. Empty-document inspection: the worker's adopt response legitimately omits
   facts when no solid exists. AdoptedExecutor._current_facts invokes build(None),
   whose successful-response branch indexes result['facts'] unconditionally.
   A read-only reproduction using the actual executor method and empty-worker
   response raises KeyError: 'facts'. Return a normal empty/mesh-only/measurable
   document state rather than forcing every inspection through solid measurements.
   Preserve drafts and existing files; do not fabricate zero-valued geometry facts.

2. Bottom opening: _hollow_and_wall is a volume/surface/bounding-box heuristic.
   _bottom_opening returns 'solid throughout: no opening to measure' without
   sectioning whenever hollow=False. That code path is confirmed. The screenshot's
   particular phone-case opening and dimensions have not been independently
   measured here. Verify openings on the intended final object using actual
   sections/geometry, including placements. A connected solid may still contain
   holes and open cavities; solid validity is not absence of an opening. Return
   UNKNOWN/UNVERIFIED if the required measurement cannot be established.

3. Change summary: key_measurements records volume_mm3, but measured_diff's
   comparison keys omit it. A real-function reproduction with unchanged bounds
   and volume 10000 -> 8000 mm3 reports 'no measurable change'. Add volume changes
   with correct units/tolerances and operation-sensitive geometry comparison.
   If geometry changed but monitored dimensions did not, say exactly that.
   Do not equate unchanged bounding dimensions with unchanged geometry.

4. Silent operations: progress overlays, elapsed time, activity bars and cautious
   historical estimates are already prepared locally. They distinguish pending
   assistant work from actual bridge modeling activity. They remain unpublished
   and require real worker/native-view/assistant validation. Do not use animation
   as evidence that geometry is valid or a stalled request is progressing.

5. Diagnostic output: the screenshot says Claude deliberately raised an exception
   to expose diagnostic text, creating another error report. Print itself is
   allowed in the sandbox; the worker result is read from result.json and stdout
   is drained separately, rather than returned as normal tool data. The precise
   script and report are needed before assigning the error's cause. Provide a
   safe read-only diagnostic/measurement path and bounded structured job logs;
   stop using build_model or deliberate exceptions to retrieve observations.
   Genuine exceptions must still produce real reports; do not suppress them.

6. Retry/target protection: _build_model creates and binds a new document before
   completing its build. Later new_document requests are refused while that
   target is protected. This is a legitimate protection with a confusing failed-
   draft recovery path. Preserve target authority, distinguish failed draft from
   completed model, and guide resuming the existing draft or explicitly authorizing
   a different target. Never bypass the guard, silently discard drafts or replay
   a timed-out mutation without checking whether it already completed.

## Proposed release qualification

Treat inspection, measurement/change reporting and safe recovery as release
blockers. Implement their corrections together with structured diagnostics and
the pending progress UI, preserving current backups and document authority.

Turn the six findings into regression cases: pristine empty FreeCAD session;
inspect fresh document; build a representative case; verify its known opening;
change internal geometry while preserving bounds; verify the summary; retrieve
diagnostics without creating geometry or raising an artificial incident; cause a
controlled failure; resume/recover the correct draft without overwriting another
model; then run a slow successful operation and verify native/communication
feedback. Include timeout/disconnect/reconnect and duplicate-request protection.

Use the real model locally on the laptop for its geometry-specific checks; do not
automatically attach a FreeCAD model to support email. The scrubbed support report
and operation trail are still needed for the exact laptop sequence.

Run the full mandatory exact-artifact download-to-first-use certification on
advertised environments after fixes. Current unit-suite success and the two
pure-function reproductions are not that certification. Nothing in this review
authorizes a new release or overrides the owner's publication hold.

Read-only reproduction evidence in the owner workspace:
.support-state/review_phone_case_findings.py and phone-case-six-findings.json.
No production code or CAD model was changed during this review.
