# CADWiz 1.2.1

Fixes for connecting your AI app the first time, found on a real Windows laptop.

- **Add to Claude works on computers that had an older CADWiz.** CADWiz did not recognise its own old entry in Claude's
  settings on Windows and stopped with an error code. It now backs the entry up and replaces it. If something else in
  Claude is named CADWiz, it asks before replacing it.
- **Pop-up windows can be read** when FreeCAD uses a dark theme.
- **Choosing Codex is clear.** The choices are "Codex app" and "Codex in a terminal". If you pick the terminal version and
  don't have it, one button switches you to the app. The same names are used everywhere.
- **Clearer buttons.** "Setup" is now "Settings", and "AIWiz" is now "Connect your AI".
- **One choice, everywhere.** The AI app you pick on one page is now the one shown on the others.
- **Connect on the Connect your AI page also turns the AI connection on.** Before, that page could finish while the
  connection was still off.
- **Problems are explained in plain words.** The support code is under Show Details.

After updating, let Claude Desktop install the updated CADWiz extension. Your models, saved versions and preferences are kept.
