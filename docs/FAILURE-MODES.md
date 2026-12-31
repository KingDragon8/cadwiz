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
| FM-05 | The Help & Support page could not be read in the dark theme (contrast 1.25 to 1). | Same cause as FM-02, for boxes with a heading. | Same as FM-02. | Simulation: every page, scrolled to the end, in both themes | 1.2.1 | 1.2.2 |
| FM-06 | The headings on Connect your AI ("Claude", "Codex app") did not show, in either theme. | 12 pixels were left for an 18-pixel heading. | Tests asked whether the heading existed, not whether it could be seen. | Simulation: headings are measured in the picture | 1.2.1 | 1.2.2 |
| FM-07 | A pale blue link on a pale background. | The link took its colour from the theme. | As FM-02. | Simulation: links must set their own colour | 1.2.1 | 1.2.2 |
| FM-08 | Found by us, not by a user: work done by hand and not yet saved was silently replaced when the AI next changed the model. | FreeCAD's document has no `Modified`; only its window document does. CADWiz asked the wrong one and always heard "no". | Tests used a stand-in document that had the missing name. | Simulation: "unsaved work survives an AI edit", in the real FreeCAD | 1.2.1 | 1.2.2 |
| FM-09 | Found by our Mac check, before release: CADWiz refused to make a variant, saying the source had unsaved changes when it had none. | The first fix for FM-08 believed FreeCAD's "modified" mark, which stays on after CADWiz's own saves and when a part is only hidden. | The simulation tested that real changes are kept, not that nothing is reported when there are none. | Simulation: "only real changes count as unsaved work" | 1.2.2 draft | 1.2.2 |
| FM-10 | Pressing Add to Claude brought up Windows' "Select an app to open this file". | The laptop had no app linked to the .mcpb file. Windows reports success anyway, so CADWiz did not notice. | The simulation recorded that the file was opened and took that as proof. It never asked "and if Claude is not there?" | Simulation: "Claude is not on this computer" and "Windows does not link the file to Claude"; `tests/test_claude_app.py` on real Windows | 1.2.1 | 1.2.2 |
| FM-11 | After an upgrade the user was told to "fully quit and reopen Claude to stop its old connector process". | CADWiz left its own work to the user. | The words were checked for codes, not for work we could do. | CADWiz closes Claude first, then opens it again. Simulation: "older CADWiz" scenes expect one window | 1.2.1 | 1.2.2 |
| FM-12 | The top of the panel looked poor: "CADWiz" small and squeezed into the corner, no margin on the left. | The panel's general text size overruled the size chosen for the name, and the top part was built without margins. | Colours were checked; sizes and positions were not. | Simulation: "top of the panel" and "every page at three widths" | 0.9.6 or earlier | 1.2.3 |
| FM-13 | Words and buttons were cut off on the right until the panel was dragged wide. | The panel could be made narrower than its contents, some rows could not wrap, and a Windows folder name counts as one unbreakable word. | Pages were looked at in one width only, and only on Linux. | Simulation: every page at three widths; nothing may leave the panel or its own box | 0.9.6 or earlier | 1.2.3 |
| FM-14 | In the Talk to list, every choice but the current one was invisible in the dark theme. | The list took its background from FreeCAD's theme and its words from CADWiz. | No list was ever opened. | Simulation: "every drop-down list opened and read" | 1.2.2 or earlier | 1.2.3 |
| FM-15 | The first line on the Communication screen was half cut off. | The Creating page opened partly scrolled down. | Text scrolled out of sight was skipped, on purpose, even at the top of a page. | Simulation: the Creating page opens at its beginning, first line whole | 1.2.2 or earlier | 1.2.3 |
| FM-16 | Found by the Windows simulation, before release: Open in slicer said "Opened" while Windows asked which app to use. | The same as FM-10, for print files. | The simulation had never pressed this button on Windows. | Simulation, press everything, with no app linked to print files | 1.2.2 or earlier | 1.2.3 |
| FM-17 | With Codex open, the user pressed Connect the Codex app and nothing connected. Codex said it had no CADWiz tool. | Codex reads its connections only when it starts, and a chat keeps the tools it began with. CADWiz saved the setting and left the restart to the user. | FM-11 was fixed for Claude only; nobody asked whether Codex had the same fault. The simulation took "setting saved" as "connected". | Simulation: nine Codex scenes, starting with "Codex is open"; `tests/test_codex_app.py` on real Windows. The real Codex app is still a check by hand. | 1.2.3 | 1.2.4 |
| FM-18 | "Your session runs in the cloud." The user asked Codex about FreeCAD in a chat that ran on OpenAI's computers, and had to work out which AI, which app and which mode to pick. | CADWiz told people to open the app themselves and listed five choices, without looking at what was on the computer. | We tested each choice, never whether a person would find the right one. | CADWiz finds the AI apps, offers the open one first, and opens a chat that runs on this computer. Simulation: "AI apps found", "One press on Connect to Codex" | 1.2.3 | 1.2.4 |
| FM-19 | Found by us, not by a user: on Linux, the install command stopped with "Could not choose one FreeCAD". | FreeCAD's own Linux download keeps its Python inside one file, and the installer looked only for a Python outside it. Codex's saved command also pointed at a folder that is gone after FreeCAD closes. | Linux was tested with FreeCAD unpacked by hand, which no customer does. | `scripts/ci/linux_install_acceptance.py`: the website's own command, on a clean computer, with the real download; then FreeCAD opens CADWiz | 1.2.3 | 1.2.4 |
| FM-20 | Found in the first real run on a desktop, before release: CADWiz opened on the management tab with no Connect button in sight; FreeCAD froze for about ten seconds while CADWiz looked for Codex; blank gaps on the setup page. | The page remembered an old connection as if it were live; the check ran in the window's own thread; Qt gave a short page the height of a long one. | The simulation always began with a new user and a quick answer. | Simulation: "the button is in sight while the connection is off", gaps measured; the wait no longer blocks the window. The real run is now a step before every release | 1.2.4 draft | 1.2.4 |
| FM-21 | Found in our own pictures of Setup, before release: the page said "Click Next" with only an Install button, and the Wiz flashed white when he blinked. | Inno Setup adds its own last sentence; a changed picture is wiped before it is drawn. | Setup had only ever been tested without its window. | `scripts/ci/windows_installer_by_hand.py` presses the real buttons, measures the flash and keeps pictures | 1.2.4 draft | 1.2.4 |

## Before any release

1. `scripts/ci/run_first_connection_simulation.sh` passes. CI runs it on every push. It plays the real panel in the real
   FreeCAD, in the light and dark themes, on a new computer and on ones with an older CADWiz.
2. Someone looks at the pictures it saves. A number can pass while the page looks wrong.
3. Every change a user can see gets a scene, including the wrong choice and the older version.
4. "We asked for it" is not "it happened". Every step that needs another program is played with that program missing.
5. Anything CADWiz can do itself is not left to the user.
6. The whole panel is pressed, not a chosen path: every button, box and list on every page, with and without a model, at three widths and in both themes, on Linux and on Windows.
7. A new check must fail on the version that had the problem. If it passes there, it checks nothing.
8. Someone looks at the pictures the simulation saves (look-*, list-*, press-*) before release.
9. A stand-in in a test may only have what the real FreeCAD has. Anything that protects the user's work is tested in the
   real FreeCAD.

10. When a fault is fixed for one AI app, the same fault is looked for in every other one.
11. The final installer is run on a real computer, CADWiz is connected to the real AI app, and a question about FreeCAD is answered.
12. The Setup window itself is clicked through on Windows (`scripts/ci/windows_installer_by_hand.py`), and its pictures are looked at.

## What the simulation does not cover

It runs on Linux with Windows paths, not on Windows. It does not press Install in the real Claude app or restart the
real Codex app, and it does not judge whether an AI's design is right. A person still does those once per release.
