# SPDX-License-Identifier: LGPL-2.1-or-later
"""Explicit desktop setup, preview, backup and one-click undo."""
from __future__ import annotations
import json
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


def connect(panel) -> None:
    qt = panel.QtWidgets
    app = str(getattr(panel.prefs, "ai_app", "claude"))
    if app == "auto":
        app, ok = qt.QInputDialog.getItem(panel.content, "Connect CADWiz", "Which AI app do you use?", ["Claude Desktop", "Codex app"], 0, False)
        if not ok:
            return
        app = "claude" if app.startswith("Claude") else "chatgpt"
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
            answer = qt.QMessageBox.question(panel.content, "Add to Claude", "Claude will open and show CADWiz. Press Install there.\n\n"
                                                "After that, Claude asks before it uses each CADWiz tool. Always allow is fine for looking, "
                                                "measuring and resizing. Keep Build with code on Ask, because it runs code on this computer.\n\n"
                                                "If an older CADWiz is connected to Claude, it is backed up and replaced. "
                                                "Your models and other connections are not changed.\n\nContinue?", qt.QMessageBox.Yes | qt.QMessageBox.No)
            if answer != qt.QMessageBox.Yes:
                return
            try:
                migrated = setup.migrate_legacy_claude()
            except setup.NameTaken:
                if ask(panel, "Add to Claude", "Claude already has something else named CADWiz. Replace it?\n\n"
                       "CADWiz saves a backup first, and Undo connection puts it back.", "Replace") != "Replace":
                    return
                migrated = setup.migrate_legacy_claude(replace=True)
            from importlib import import_module
            gui = import_module("PySide.QtGui")
            core = import_module("PySide.QtCore")
            if not gui.QDesktopServices.openUrl(core.QUrl.fromLocalFile(str(bundle))):
                if migrated:
                    setup.undo_claude()
                raise ValueError("CW-SETUP-OPEN: CADWiz couldn't open Claude. Open Claude yourself, go to Settings, Extensions, and install this file: " + str(bundle))
            if migrated:
                qt.QMessageBox.information(panel.content, "Finish the Claude upgrade", "After pressing Install in Claude, fully quit and reopen Claude to stop its old connector process. Your old CADWiz entry is backed up and Undo is available.")
        else:
            values = setup.server_values(info)
            # Retain beta.4's authenticated reconnect for an already-correct entry.
            import tomllib
            path = setup.config_path()
            existing = tomllib.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
            if existing.get("mcp_servers", {}).get("cadwiz") == values:
                qt.QMessageBox.information(panel.content, "Codex connection configured", "Open Codex and ask: What’s open in FreeCAD? If it was already open, fully quit and reopen it to load the CADWiz connection. Your existing configuration was kept.")
                return
            text = ("Add CADWiz to Codex on this computer?\n\n"
                    "Only CADWiz’s own connection settings will change. A backup and Undo connection are included. "
                    "Other assistant settings and your models are kept.\n\n"
                    "After approving, fully quit and reopen Codex, then ask what is open in FreeCAD.")
            answer = qt.QMessageBox.question(panel.content, "Connect Codex", text, qt.QMessageBox.Yes | qt.QMessageBox.No)
            if answer != qt.QMessageBox.Yes:
                return
            setup.connect(info)
            qt.QMessageBox.information(panel.content, "Connection saved", "Fully quit and reopen Codex, then ask: What's open in FreeCAD? The light turns green after that assistant checks in.")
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
        panel.QtWidgets.QMessageBox.information(panel.content, "Connection undone", "CADWiz's previous OpenAI entry was restored. Other settings and models were kept. Fully quit and reopen the assistant.")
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
