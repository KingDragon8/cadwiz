<p align="center"><img src="freecad/CADWiz/Resources/icons/cadwiz-256.png" width="128" alt="CADWiz logo"></p>

# CADWiz

**A smart CAD buddy for 3D-printer owners, inside FreeCAD.**

CADWiz adds a panel to FreeCAD that stays with you in every workbench. On it you
can see your model, mark on it, step back through every version you've saved, and
check the part against your own printer before you print. CADWiz works on your
real FreeCAD files. It builds ordinary, editable FreeCAD parts, backs up your file
before the first change, and never deletes anything of yours.

You tell CADWiz what you want in plain words ("make the lip 18 mm tall", "what's
the wall thickness here?", "make me a phone stand"). It works with the assistant
app **you** choose: **Claude Desktop**, the **Codex app**, or **Codex in a terminal** (OpenAI calls it Codex CLI).
Choose the route in **Connect your AI**. CADWiz does the work in FreeCAD; the assistant is
just how you talk to it. CADWiz makes no paid calls of its own.

**Your AI app can run code on this computer.** It builds parts by sending FreeCAD code to CADWiz, which runs it in a
restricted, separate FreeCAD on a copy of your model. The connection is off until you turn it on, and your app asks
before it uses each CADWiz tool. See [What your AI app may do](#what-your-ai-app-may-do).

![The CADWiz panel docked in FreeCAD](docs/img/cadwiz-panel-in-freecad.png)

*The CADWiz panel in FreeCAD, freshly installed (real screenshot; no assistant connected yet, so the light is red).*

---

> ### Need help or have an idea?
>
> Press **Get help — assistant or email** on the home panel. Ask your connected
> assistant for help, or email **support@cadwiz.app** for automatic software support.
> Describe installation, connection or other software problems, or suggest a feature.
> Reply to the same email thread to continue. Your CAD files are never attached
> automatically. See [support options and service status](https://cadwiz.app/support).
>
> - **From inside CADWiz:** open the panel's **Setup** page, then **Help**.
>   **Report a problem** saves a picture of FreeCAD and what just happened, and
>   **Get help** opens the feedback page with the details filled in. Or tell your
>   assistant *"send this to the CADWiz team"*. It shows you exactly what would be
>   sent, and sends nothing without your yes.
> - **On the web:** [cadwiz.app/feedback](https://cadwiz.app/feedback). Report a
>   bug, suggest an idea or vote on others'. No GitHub account needed.
> - **If you like it,** tell us that too, and tell a friend with a 3D printer.
>   Every comment is read.

---

## Working offline and finding saved versions

After installation, you can open and edit a local model in FreeCAD without internet access. CADWiz Doctor runs locally. Claude Desktop needs internet access to answer new cloud AI requests even when its local CADWiz connector is detected. Reconnect before asking Claude to continue. Check the current model before repeating an interrupted edit.

Automatic editing checkpoints for an existing model go in `CADWiz History/<model filename>/` alongside the original. Explicitly saving a milestone with the CADWiz versions tool creates a numbered copy beside the main model. Earlier adjacent versions remain restorable where they were saved. FreeCAD's own document-save backups have separate settings.

## Offline help and installation checks

Open **Setup → CADWiz Doctor** for read-only checks, or run
`python freecad/CADWiz/integrations/cadwiz_plugin/doctor.py` if the workbench cannot load.
Use **Copy instructions for my assistant** for version-matched help.
See [the support guide](freecad/CADWiz/docs/CADWIZ-SUPPORT.md) and [0.8.8 changes](docs/RELEASE-NOTES-0.8.8.md).

## Optional AI provider connections

Open **Free AIWiz** for provider guides, account setup and connection status.
Secure API-key enrollment uses Windows Credential Manager, macOS Keychain or
Linux Secret Service. Automatic API generation and provider switching are not
enabled; existing assistant connections remain available. See the
[1.0 release notes](docs/RELEASE-NOTES-1.0.0.md).

## Status

**CADWiz 1.2.** The AI connection is off until you turn it on, changing a size is separate from running code, and the
add-on needs no other Python package. See [1.2.4 changes](docs/RELEASE-NOTES-1.2.4.md), [1.2.3 changes](docs/RELEASE-NOTES-1.2.3.md), [1.2.2 changes](docs/RELEASE-NOTES-1.2.2.md), [1.2.1 changes](docs/RELEASE-NOTES-1.2.1.md), [1.2.0 changes](docs/RELEASE-NOTES-1.2.0.md) and [1.0 changes](docs/RELEASE-NOTES-1.0.0.md).

- **Works:** seeing and measuring your model; building and editing parts as
  editable FreeCAD models; pictures to choose from before anything is built;
  marks on the model; Model History for saved versions; print checks for your
  printer; STL / 3MF / STEP export; technical drawing sheets; bringing in and
  repairing meshes.
- **Not yet:** FEM, CAM, architecture, surfaces and assemblies (planned for
  "CADWiz 2.0"). macOS and Linux are supported; platform testing varies.

Full list: [known limitations](freecad/CADWiz/docs/KNOWN-LIMITATIONS.md).

## What you need

- **FreeCAD 1.1 or newer**, the latest release is best (1.1.4 today): [freecad.org/downloads](https://www.freecad.org/downloads.php)
- **One supported assistant:** Claude Desktop, the Codex app or Codex
  in a terminal, signed in to your own account. Account access and service limits
  are controlled by that assistant provider; CADWiz makes no paid model calls.
- **Windows 10 or 11** is the most tested. **Macintosh (macOS) and Linux** are also supported.

## Install

**Windows · Macintosh (macOS) · Linux.** Choose your system on the download page.
Linux uses a local MCP client such as Codex CLI; the Windows/Mac desktop assistant
apps are not Linux prerequisites. In **Connect your AI**, choose **Codex in a terminal**,
use **Connect**, and start a new CLI session after reviewing the settings. Use
**Manual connection** for another compatible client. The connector runs on
FreeCAD's own Python and needs no other package.


1. Follow the illustrated guide at [cadwiz.app/download](https://cadwiz.app/download).
2. On Windows, download and open **CADWiz Setup.exe**, confirm the detected FreeCAD, then click **Install CADWiz**. On macOS/Linux, extract the complete ZIP and use the workbench-only installer described below.
3. Choose your assistant in **Connect your AI**, connect it, and ask it what is open in FreeCAD.

### Mac installation and recovery

Save work and quit FreeCAD. Extract the complete ZIP in Downloads, then run
`Install-CADWiz.command` (or `bash scripts/install_macos.sh` from the extracted
folder). A custom app can be selected with `FREECAD_APP='/path/FreeCAD.app'`.
On Linux use `bash scripts/install.sh`; custom runtimes use `FREECAD_PY`.
The selected FreeCAD supplies the actual user directory. The installer does not
use Git, pip or assistant configuration, and stops rather than guessing when
multiple runtimes are found. It preserves previous installs outside Mod and
prints a rollback manifest. Restart FreeCAD, select CADWiz and confirm its panel;
repeat the restart twice before considering the repair verified. Configure your
assistant through Connect your AI afterward. A copied folder is not a startup test.

See [0.9.2 findings, verification gates and rollback](docs/RELEASE-NOTES-0.9.2.md).
Native Mac CI verified clean install, upgrade, nested recovery, restarts and
network-denied startup on both case-insensitive and case-sensitive APFS with
FreeCAD 1.1.4. Windows installer lifecycle and Linux native checks passed.
Neil's physical Mac and individual assistant account enrollment remain unverified.
Automatic provider switching is not enabled; API enrollment is separate from CAD execution.

The connector uses FreeCAD's own Python. Hosted native Mac checks and the individual customer's account setup are different checks; neither should be inferred from an installed folder. Installation tests do not call paid model services.

<details><summary>Advanced: install by hand (legacy fallback)</summary>

### Manual installation

**Windows ZIP (advanced alternative):**
1. Download the latest `cadwiz-<version>.zip` from
   [cadwiz.app/download](https://cadwiz.app/download) and unzip it.
2. Close FreeCAD, and quit your assistant app fully: right-click its icon by the clock
   and choose **Quit** (closing its window leaves it running, and it reads CADWiz's
   settings only when it starts).
3. Double-click **`install_windows.bat`** from the fully extracted ZIP. It verifies
   FreeCAD and its user folder, checks that the connector starts, and installs
   CADWiz with recovery backups. If FreeCAD is missing, follow the displayed
   official download link. No separate Python, administrator access or pip is needed.
   It adds **CADWiz** to the Start menu and optionally the desktop. Unknown or
   duplicate installations are preserved for support to resolve.
4. Open FreeCAD, then use CADWiz **Setup** to connect your assistant. The installer
   itself does not modify assistant settings. See the
   [Windows installation and recovery guide](docs/RELEASE-NOTES-0.8.9.md).

**To remove CADWiz:** Start menu > CADWiz > **Uninstall CADWiz** (or double-click
`uninstall_windows.bat`). It removes CADWiz, its shortcuts and its entry in your
assistant app's settings, and keeps your models and their versions.

**macOS:** Extract the complete ZIP, close FreeCAD, then run `Install-CADWiz.command`
(or `bash scripts/install_macos.sh`). Do not copy the outer versioned ZIP folder
into Mod.

**Linux:** Use one installation route: FreeCAD Addon Manager, or extract the
complete ZIP outside Mod and run `bash scripts/install.sh` with the selected
FreeCAD Python. Do not manually copy a release folder into Mod or combine
routes. If both routes were used, save and close FreeCAD, run Check Installation
first, then use the ZIP repair installer; it preserves recognized copies in
a rollback directory outside Mod. If an unverified versioned folder is found,
stop and request support rather than deleting it. Configure the assistant
through Connect your AI after restarting FreeCAD.
Linux Claude setup uses Connect your AI and the
CADWiz extension with the official Claude Desktop Linux beta on a supported
distribution. A browser login alone is not a local connection. Flatpak and
old-CPU compatibility require separate verification; see
[Linux qualification](docs/LINUX-CLAUDE-QUALIFICATION.md).

**FreeCAD Addon Manager:** once CADWiz is listed, open **Tools > Addon manager**,
search for **CADWiz**, press **Install**, and restart FreeCAD. Use Connect your AI
to connect your assistant; do not run a second installation route.

**Assistant settings by hand:** the panel writes these for you. If you need to add them yourself, for Claude Desktop that's
`%APPDATA%\Claude\claude_desktop_config.json`, under `"mcpServers"`:

```json
"cadwiz": {
  "command": "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe",
  "args": ["C:\\Users\\<you>\\AppData\\Roaming\\FreeCAD\\v1-1\\Mod\\CADWiz\\freecad\\CADWiz\\integrations\\cadwiz_plugin\\offline_launcher.py"]
}
```

For the ChatGPT desktop app, it's `%USERPROFILE%\.codex\config.toml`:

```toml
[mcp_servers.cadwiz]
command = 'C:\Program Files\FreeCAD 1.1\bin\python.exe'
args = ['C:\Users\<you>\AppData\Roaming\FreeCAD\v1-1\Mod\CADWiz\freecad\CADWiz\integrations\cadwiz_plugin\offline_launcher.py']
```

</details>

## First use

1. **Open FreeCAD.** The **CADWiz panel** appears on the right and stays there in
   every workbench.
2. **Choose your assistant** at the top of the panel: **Claude**, **ChatGPT**, or
   **Whichever app I have open**.
3. **Press Turn on AI connection.** CADWiz helps you add it to that app the first
   time and remembers your choice. Within a minute the light turns **green**; if it
   stays red, the panel says what to check. **Setup > Turn off AI connection** stops it.
4. **Say what you want.** Try *"What's open in FreeCAD?"*, *"Make me a phone stand
   for my desk"*, or open a model and say *"Make this 10 mm taller"*.
5. **Point at things.** Draw on the model in the panel (point, circle, arrow...)
   and press **Show** (the button carries the name of the assistant you chose). Then say *"this"*.

The panel's **Setup** page holds your printer, your material, and how much you
want explained or asked first.

## What your AI app may do

Your app (Claude or ChatGPT/Codex) asks before it uses each CADWiz tool, and you decide what it may do without asking.
CADWiz tells the app what each tool does and never asks it to skip your approval.

| | Tools | Our advice |
|---|---|---|
| **Look** | Look at the open model, take pictures, measure, check for printing, see what you selected or marked | Always allow is fine. They change nothing in your model. |
| **Resize** | Change sizes (`edit_object`) | Always allow is fine. It accepts only numbers, and a copy is saved first. |
| **Run code** | Build with code (`build_model`), Edit a shape with code (`edit_shape`) | Leave on Ask. If you always allow these, your AI runs code on your computer without showing you first. A whole part is normally one approval. |
| **Files** | Open, save, export, choose the working file, bring in or replace a 3D file | Leave on Ask. |

The connection listens only on this computer, needs a secret key that changes each time, and refuses requests from web
pages. While it is on, the panel says so. FreeCAD code from the AI runs without network access, other programs, or files
outside the project folder.

## Help, bugs and ideas

- **In CADWiz:** Setup page > Help > **Report a problem** / **Get help**, or ask
  your assistant to send it.
- **[cadwiz.app/feedback](https://cadwiz.app/feedback)**: bugs, ideas, questions
  and votes. No GitHub account needed.
- **Discord:** *link to be added.*
- **GitHub Issues**, if you use GitHub.
- **Security problems:** please report privately; see [SECURITY.md](SECURITY.md).

## Make it yours

You have the code: [docs/CUSTOMIZING.md](docs/CUSTOMIZING.md) shows how to rename
a button or add your own in one line. [CONTRIBUTING.md](CONTRIBUTING.md) says how
to send changes back.

## Licence and name

Free software under the **GNU LGPL, version 2.1 or later** ([LICENSE](LICENSE)),
the same licence family as FreeCAD. The **CADWiz name and logo are not** covered
by that licence: forks must use a different name and logo
([TRADEMARK.md](TRADEMARK.md)). Third-party parts and their licences are in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Credits

Built on [FreeCAD](https://www.freecad.org), the free and open-source parametric
3D modeller, and its community. Releases before 1.2.0 included code from freecad-robust-mcp (MIT) and freecad-ai (LGPL);
thank you to their authors.
