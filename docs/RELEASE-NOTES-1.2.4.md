# CADWiz 1.2.4

- **One button to connect.** CADWiz finds Claude and Codex on the computer and puts the one that is open first.
- **Codex connects without a manual restart.** Codex reads its connections only when it starts. CADWiz now closes Codex,
  adds itself, opens Codex again and starts a new chat with the first question typed in. It asks before it closes Codex.
- Connecting again repairs a Codex that was never restarted, instead of only saying it is configured.
- If the Codex app is not on the computer, CADWiz says so and offers to get it.
- **Linux:** the install command finds FreeCAD by itself, including FreeCAD's own AppImage download.
