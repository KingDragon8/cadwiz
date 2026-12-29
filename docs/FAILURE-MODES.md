# CADWiz failure modes

What has gone wrong for real people, why our checks missed it, and the check that now catches it. Add a row whenever a
user finds something first. A row is closed only when its check has been seen to FAIL on the version that had the
problem and PASS on the fix.

| # | What the user saw | Cause | Why we missed it | What catches it now | Failed on | Passes on |
|---|---|---|---|---|---|---|
| FM-01 | "CW-SETUP-CONFLICT: Another connector uses the name cadwiz". Claude could not be connected on a laptop that once had an older CADWiz. | `str()` of a list doubles Windows backslashes, so CADWiz never recognised its own old entry. In every version from 0.6.0 to 1.2.0. | The test's sample path used `/`. No test began from a computer with an older CADWiz. | `tests/test_install_setup.py` (real Windows paths) and the simulation's "older CADWiz" scenes | 1.2.0 | 1.2.1 |
| FM-02 | The words in CADWiz's pop-up windows could not be read (contrast 1.1 to 1). | The panel set its own dark text, but not a background, for pop-ups. FreeCAD's dark theme supplied a dark one. | Nobody opened the pop-ups in the dark theme. October's fix covered the panel only. | Simulation: every pop-up's contrast is measured in both themes | 1.2.0 | 1.2.1 |
| FM-03 | "Codex CLI not installed", with the Codex app open. | Two Codex choices with similar names; the message told people to install something they did not need. | No test chose the wrong one, as a person would. | Simulation: "Codex app user picked the terminal version" | 1.2.0 | 1.2.1 |
| FM-04 | Support codes and "[Errno 2] No such file" shown as messages. | Errors were shown as raised. | Tests checked for the code, not for what a person reads. | Simulation: every window is checked for codes and programmer's terms | 1.2.0 | 1.2.1 |
| FM-05 | The Help & Support page could not be read in the dark theme (contrast 1.25 to 1). | Same cause as FM-02, for boxes with a heading. | Same as FM-02. | Simulation: every page, scrolled to the end, in both themes | 1.2.1 | 1.2.2 (unreleased) |
| FM-06 | The headings on Connect your AI ("Claude", "Codex app") did not show, in either theme. | 12 pixels were left for an 18-pixel heading. | Tests asked whether the heading existed, not whether it could be seen. | Simulation: headings are measured in the picture | 1.2.1 | 1.2.2 (unreleased) |
| FM-07 | A pale blue link on a pale background. | The link took its colour from the theme. | As FM-02. | Simulation: links must set their own colour | 1.2.1 | 1.2.2 (unreleased) |
| FM-08 | Found by us, not by a user: work done by hand and not yet saved was silently replaced when the AI next changed the model. | FreeCAD's document has no `Modified`; only its window document does. CADWiz asked the wrong one and always heard "no". | Tests used a stand-in document that had the missing name. | Simulation: "unsaved work survives an AI edit", in the real FreeCAD | 1.2.1 | 1.2.2 (unreleased) |

## Before any release

1. `scripts/ci/run_first_connection_simulation.sh` passes. CI runs it on every push. It plays the real panel in the real
   FreeCAD, in the light and dark themes, on a new computer and on ones with an older CADWiz.
2. Someone looks at the pictures it saves. A number can pass while the page looks wrong.
3. Every change a user can see gets a scene, including the wrong choice and the older version.

4. A stand-in in a test may only have what the real FreeCAD has. Anything that protects the user's work is tested in the
   real FreeCAD.

## What the simulation does not cover

It runs on Linux with Windows paths, not on Windows. It does not press Install in the real Claude app or restart the
real Codex app, and it does not judge whether an AI's design is right. A person still does those once per release.
