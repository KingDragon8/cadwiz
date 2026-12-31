# SPDX-License-Identifier: LGPL-2.1-or-later
"""Explicit desktop setup, preview, backup and one-click undo."""
from __future__ import annotations
import json
import shutil
from pathlib import Path
from . import install_setup as setup


def show_problem(panel, title, error) -> None:
    """Plain words first; the support code only under Show Details."""
    qt = panel.QtWidgets
    text, code = setup.plain(error)
    box = qt.QMessageBox(panel.content)
    box.setIcon(qt.QMessageBox.Warning)
    box.setWindowTitle(title)
    box.setText(text)
    if code:
        box.setDetailedText("For support: " + code)
    box.exec() if hasattr(box, "exec") else box.exec_()


def ask(panel, title, text, *choices):
    """A question with named buttons and Cancel. The chosen name, or None."""
    qt = panel.QtWidgets
    box = qt.QMessageBox(panel.content)
    box.setWindowTitle(title)
    box.setText(text)
    buttons = {name: box.addButton(name, qt.QMessageBox.AcceptRole) for name in choices}
    cancel = box.addButton(qt.QMessageBox.Cancel)
    box.setEscapeButton(cancel)
    box.setDefaultButton(buttons[choices[0]])
    box.exec() if hasattr(box, "exec") else box.exec_()
    return next((name for name, button in buttons.items() if box.clickedButton() is button), None)


def wait_for(panel, words, work):
    """Do something slow without freezing FreeCAD, and say what it is."""
    import threading
    page = getattr(panel, "free_ai", None)
    done = {}

    def run():
        try:
            done["result"] = work()
        except Exception as error:  # noqa: BLE001 - raised again below, in the window's own thread
            done["error"] = error
    thread = threading.Thread(target=run, name="cadwiz-setup-step", daemon=True)
    loop, timer = panel.QtCore.QEventLoop(), panel.QtCore.QTimer()
    timer.timeout.connect(lambda: None if thread.is_alive() else loop.quit())
    if page is not None:
        page.busy(words)
    panel.connect_button.setEnabled(False)
    thread.start()
    timer.start(50)
    try:
        loop.exec() if hasattr(loop, "exec") else loop.exec_()
    finally:
        timer.stop()
        panel.connect_button.setEnabled(True)
        if page is not None:
            page.busy()
    if "error" in done:
        raise done["error"]
    return done.get("result")


def select_app(panel, app) -> None:
    """One choice of AI app, everywhere it is shown."""
    panel.prefs.ai_app = app
    if app != "auto":
        panel.prefs.ai_setup_route = app
    panel.save_preferences()
    choice = getattr(panel, "ai_choice", None)
    if choice is not None and app in choice.keys:
        choice.combo.blockSignals(True)
        choice.combo.setCurrentIndex(choice.keys.index(app))
        choice.combo.blockSignals(False)
    page = getattr(panel, "free_ai", None)
    if page is not None and app != "auto" and page.route != app:
        page.choose(app, persist=False)


def connect_claude_app(panel, bundle) -> None:
    """Everything CADWiz can do itself, it does. The user presses Yes here and Install in Claude."""
    from . import claude_app
    qt = panel.QtWidgets
    opener = panel.QtGui.QDesktopServices
    takes_file = claude_app.takes_file()
    if not takes_file and not claude_app.installed():
        if ask(panel, "Add to Claude", "The Claude app isn't on this computer yet.\n\nGet it, open it and sign in. "
               "Then come back here and press Add to Claude again.", "Get Claude") == "Get Claude":
            opener.openUrl(panel.QtCore.QUrl(claude_app.DOWNLOAD))
        return
    old = setup.old_claude_entry()
    after = ("After that, Claude asks before it uses each CADWiz tool. Always allow is fine for looking, "
             "measuring and resizing. Keep Build with code on Ask, because it runs code on this computer.")
    if old:
        start = ("Claude has an older CADWiz connection." if old == "ours" else
                 "Claude already has something else named CADWiz. CADWiz can take its place.")
        text = (start + "\n\nCADWiz will close Claude, remove the old connection and open Claude again. "
                "If Claude is busy with something, let it finish first.\n\nWhen Claude opens, press Install.\n\n" + after)
        if ask(panel, "Add to Claude", text, "Continue") != "Continue":
            return
        closed = wait_for(panel, "Closing Claude…", claude_app.close)
        migrated = setup.migrate_legacy_claude(replace=old == "other")
    else:
        if qt.QMessageBox.question(panel.content, "Add to Claude", "Claude will open and show CADWiz. Press Install there.\n\n" + after +
                                   "\n\nContinue?", qt.QMessageBox.Yes | qt.QMessageBox.No) != qt.QMessageBox.Yes:
            return
        closed, migrated = True, []
    if not takes_file or not opener.openUrl(panel.QtCore.QUrl.fromLocalFile(str(bundle))):
        # Windows has no link from this file to Claude: put the file where it is the only one.
        folder = setup.data_dir() / "Add to Claude"
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundle, folder / "CADWiz.mcpb")
        if ask(panel, "Add to Claude", "This computer doesn't know that Claude opens CADWiz's file, so please hand it over:\n\n"
               "1. Open Claude.\n2. Press Show the file below.\n3. Drag CADWiz.mcpb onto the Claude window, then press Install.",
               "Show the file") == "Show the file":
            opener.openUrl(panel.QtCore.QUrl.fromLocalFile(str(folder)))
    if migrated and not closed:
        qt.QMessageBox.information(panel.content, "Add to Claude", "After you press Install in Claude, restart this computer. "
                                   "That clears the old connection.")


def connect_codex_app(panel, info) -> None:
    """CADWiz adds itself, restarts Codex and opens a new chat. The user presses Continue, then Enter."""
    from . import codex_app
    from .connect_claude import Connector
    from .connection_control import reconnect
    from .side_by_side import follow
    qt = panel.QtWidgets
    link = codex_app.takes_link()

    def new_chat():
        return link and panel.QtGui.QDesktopServices.openUrl(panel.QtCore.QUrl(codex_app.NEW_CHAT, panel.QtCore.QUrl.StrictMode))
    if setup.codex_has(info) and wait_for(panel, "Checking whether Codex is already connected…", lambda: reconnect("chatgpt")):
        follow(panel, "chatgpt")
        if not new_chat():
            qt.QMessageBox.information(panel.content, "Codex is connected",
                                       "Codex can see FreeCAD. Start a new chat in Codex and ask: " + codex_app.QUESTION)
        return
    if not link and not codex_app.running():
        picked = ask(panel, "Connect Codex", "CADWiz can't find the Codex app on this computer.\n\nIf you don't have it, get it and sign in. "
                     "Then come back here and press Connect the Codex app again.\n\nIf you do have it, choose Connect anyway.",
                     "Get Codex", "Connect anyway")
        if picked == "Get Codex":
            from .aiwiz import desktop_route
            panel.QtGui.QDesktopServices.openUrl(panel.QtCore.QUrl(desktop_route("chatgpt")[1]))
        if picked != "Connect anyway":
            return
    busy = codex_app.running()
    text = ("CADWiz will close Codex, connect to it and open it again. If Codex is busy with something, let it finish first."
            if busy else "CADWiz will connect to Codex and open it.")
    if ask(panel, "Connect Codex", text + "\n\nCodex opens on a new chat with a question already typed in. Press Enter to send it.\n\n"
           "Your chats, models and other Codex settings are kept.", "Continue") != "Continue":
        return
    closed = wait_for(panel, "Closing Codex…", codex_app.close) if busy else True      # first, so Codex cannot write its settings over ours
    try:
        setup.connect(info)
    finally:
        follow(panel, "chatgpt")
        opened = new_chat()
    if not closed:
        qt.QMessageBox.information(panel.content, "Connect Codex", "Codex is still running with its old settings. Restart this computer, "
                                   "open FreeCAD and Codex, and start a new chat.")
    elif not opened:
        qt.QMessageBox.information(panel.content, "Connect Codex", "CADWiz is connected. Now open Codex, start a new chat and ask: " + codex_app.QUESTION)
    else:
        panel.connector = Connector(app="chatgpt", ask=lambda _app: {"running": True, "appid": ""})   # shows the progress


def connect_codex_terminal(panel, info) -> None:
    qt = panel.QtWidgets
    after = "Start Codex again in the terminal, then ask: What's open in FreeCAD?"
    if setup.codex_has(info):
        qt.QMessageBox.information(panel.content, "Connect Codex", "CADWiz is already set up in Codex. " + after)
        return
    if ask(panel, "Connect Codex", "Add CADWiz to Codex in the terminal?\n\nYour other Codex settings and your models are kept, "
           "and Undo connection takes it out again.", "Continue") != "Continue":
        return
    setup.connect(info)
    qt.QMessageBox.information(panel.content, "Connect Codex", "CADWiz is added. " + after)


def connect(panel) -> None:
    qt = panel.QtWidgets
    app = str(getattr(panel.prefs, "ai_app", "claude"))
    if app == "auto":
        from . import ai_here
        try:
            found = ai_here.look()
        except Exception:  # noqa: BLE001 - then the user chooses
            found = {}
        order = ai_here.in_order(found) or list(ai_here.NAMES)
        if len(found) == 1 or list(found.values()).count("open") == 1:
            app = order[0]
        else:
            picked = ask(panel, "Connect your AI", "Which AI app do you use?", *(ai_here.NAMES[key] for key in order))
            if picked is None:
                return
            app = next(key for key in order if ai_here.NAMES[key] == picked)
        select_app(panel, app)
    try:
        if app == "codex_cli":
            from .codex_cli import probe
            check = probe()
            if not check.get("authenticated"):
                picked = ask(panel, "Which Codex do you use?",
                             "CADWiz is set to use Codex in a terminal window, and " +
                             ("that isn't installed on this computer." if not check.get("installed") else "it isn't ready. " + check["guidance"]) +
                             "\n\nIf you use the Codex app, with its own window, choose Use the Codex app. There is nothing to install.",
                             "Use the Codex app", "How to get the terminal version")
                if picked == "How to get the terminal version":
                    from .aiwiz import desktop_route
                    panel.QtGui.QDesktopServices.openUrl(panel.QtCore.QUrl(desktop_route("codex_cli")[1]))
                if picked != "Use the Codex app":
                    return
                select_app(panel, "chatgpt")
                app = "chatgpt"
        info = setup.runtime()
        if app == "codex_cli":
            info = dict(info, client_app="codex_cli")
        if app == "claude":
            bundle = Path(info["addon"]) / "Resources/CADWiz.mcpb"
            if not bundle.is_file():
                raise ValueError("CW-SETUP-BUNDLE: A CADWiz file that Claude needs is missing. Install CADWiz again, then press Add to Claude.")
            connect_claude_app(panel, bundle)
        else:
            from .codex_app import on_this_system
            connect_codex_app(panel, info) if app == "chatgpt" and on_this_system() else connect_codex_terminal(panel, info)
    except Exception as error:
        show_problem(panel, "CADWiz connection", error)


def undo(panel) -> None:
    try:
        if (setup.data_dir() / "duplicate-undo.json").exists():
            setup.undo_duplicates()
            panel.QtWidgets.QMessageBox.information(panel.content, "Old add-on restored", "The previous add-on folder was restored. Restart FreeCAD. No models were deleted.")
            return
        if (setup.data_dir() / "claude-undo.json").exists():
            setup.undo_claude()
            panel.QtWidgets.QMessageBox.information(panel.content, "Old Claude connector restored", "The previous CADWiz entry was restored. Uninstall the new CADWiz extension in Claude before restarting Claude to avoid duplicate connections. Other connectors and models were kept.")
            return
        setup.disconnect()
        panel.QtWidgets.QMessageBox.information(panel.content, "Connection undone", "CADWiz put Codex's settings back as they were. Your chats and models were not touched. Codex lets go the next time it starts.")
    except Exception as error:
        show_problem(panel, "Undo connection", error)


def values(panel) -> None:
    try:
        info = setup.runtime()
        if str(getattr(panel.prefs, "ai_app", "")) == "codex_cli":
            info = dict(info, client_app="codex_cli")
        connection = setup.server_values(info)
        qt = panel.QtWidgets
        dialog = qt.QDialog(panel.content)
        dialog.setWindowTitle("Advanced connection settings")
        layout = qt.QVBoxLayout(dialog)
        explanation = qt.QLabel("Only use these settings if the main Connect button could not configure your assistant. Copy them into its MCP connector settings; this is not a separate chat or an API-key entry.", dialog)
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        for label, value in [("Name", "cadwiz"), ("Type", "STDIO"), ("Command", info["python"]),
                             ("Arguments", json.dumps(connection["args"]))]:
            row = qt.QHBoxLayout()
            row.addWidget(qt.QLabel(label))
            edit = qt.QLineEdit(value)
            edit.setReadOnly(True)
            row.addWidget(edit)
            button = qt.QPushButton("Copy")
            button.clicked.connect(lambda _checked=False, v=value: qt.QApplication.clipboard().setText(v))
            row.addWidget(button)
            layout.addLayout(row)
        layout.addWidget(qt.QLabel('Environment: CADWIZ_CLIENT_APP = ' + connection['env']['CADWIZ_CLIENT_APP'] + '. Save, then restart the assistant.'))
        dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
    except Exception as error:
        show_problem(panel, "Manual connection", error)
