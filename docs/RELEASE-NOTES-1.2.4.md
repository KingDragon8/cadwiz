# CADWiz 1.2.4

- **One button to connect.** CADWiz finds Claude and Codex on the computer and puts the one that is open first.
- **Codex connects without a manual restart.** Codex reads its connections only when it starts. CADWiz now closes Codex,
  adds itself, opens Codex again and starts a new chat with the first question typed in. It asks before it closes Codex.
- Connecting again repairs a Codex that was never restarted, instead of only saying it is configured.
- If the Codex app is not on the computer, CADWiz says so and offers to get it.
- **Linux:** the install command finds FreeCAD by itself, including FreeCAD's own AppImage download.
- **The CADWiz icon opens everything.** Once an AI app has been connected, the icon opens FreeCAD and that app side by
  side on one screen (Windows) and connects them. Settings can turn this off. Opening plain FreeCAD never starts an AI app.
- **The Wiz can be seen, and he blinks.** A larger Wiz beside the name, in the panel and in the Windows installer.
- **One Install button.** When Setup finds FreeCAD, there is one page: press Install, then Finish.
- **Reconnecting takes seconds again.** On a computer with a long CADWiz history, an AI app could take minutes to find
  FreeCAD after it was reopened. Old connection files no longer slow it down.
