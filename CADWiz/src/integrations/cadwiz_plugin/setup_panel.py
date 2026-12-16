# SPDX-License-Identifier: LGPL-2.1-or-later
"""Explicit desktop setup, preview, backup and one-click undo."""
from __future__ import annotations
import json
from pathlib import Path
from . import install_setup as setup


def _select_window(panel) -> None:
    choose = getattr(panel.bridge(), "select_current", None)
    if callable(choose):
        choose()


def connect(panel) -> None:
    qt = panel.QtWidgets
    app = str(getattr(panel.prefs, "ai_app", "claude"))
    if app == "auto":
        app, ok = qt.QInputDialog.getItem(panel.content, "Connect CADWiz", "Which desktop assistant?", ["Claude Desktop", "OpenAI / Codex"], 0, False)
        if not ok:
            return
        app = "claude" if app.startswith("Claude") else "chatgpt"
    try:
        from .flatpak_transport import in_sandbox
        if in_sandbox():
            from . import setup_startup
            if setup_startup.status["code"] != "CW-SETUP-FLATPAK-HOST":
                raise ValueError(setup_startup.status["message"])
            mode = "claude" if app == "claude" else "codex-cli" if app == "codex_cli" else "codex"
            command = "python3.11 CADWiz/src/integrations/cadwiz_plugin/flatpak_host.py --connect " + mode
            answer = qt.QMessageBox.question(panel.content, "Select Flatpak FreeCAD",
                "Select this FreeCAD window for your host assistant? No permissions will change.",
                qt.QMessageBox.Yes | qt.QMessageBox.No)
            if answer == qt.QMessageBox.Yes:
                _select_window(panel)
                qt.QApplication.clipboard().setText(command)
                qt.QMessageBox.information(panel.content, "Host connection setup",
                     "Extract the trusted CADWiz release ZIP separately on the host. Open a terminal in that extracted release folder (not the Flatpak add-on folder) and run this copied command:\n" + command +
                     "\nRestart the assistant after host setup. A Flatpak restart requires selecting its window again.")
            return
        if app == "codex_cli":
            from .codex_cli import probe
            check = probe()
            if not check.get("authenticated"):
                qt.QMessageBox.information(panel.content, "Codex CLI: " + check["state"], check["guidance"])
                return
        from . import setup_startup
        info = setup_startup.current_runtime
        if info is None:
            raise ValueError(setup_startup.status["message"])
        if app == "codex_cli":
            info = dict(info, client_app="codex_cli")
        if app == "claude":
            bundle = Path(info["addon"]) / "Resources/CADWiz.mcpb"
            if not bundle.is_file():
                raise ValueError("CW-SETUP-BUNDLE: The Claude extension is missing. Reinstall CADWiz through Addon Manager.")
            answer = qt.QMessageBox.question(panel.content, "Add to Claude", "Claude will show its extension installation screen. Press Install there. Claude may ask permission for each CADWiz tool. Choose Always allow for a tool you trust, or Allow once for a single use. If an old CADWiz connector is present, CADWiz will save a backup and remove only that old entry to prevent duplicate connections. Undo is available. Other connectors and models are kept. Continue?", qt.QMessageBox.Yes | qt.QMessageBox.No)
            if answer != qt.QMessageBox.Yes:
                return
            migrated = setup.migrate_legacy_claude()
            from importlib import import_module
            gui = import_module("PySide.QtGui")
            core = import_module("PySide.QtCore")
            if not gui.QDesktopServices.openUrl(core.QUrl.fromLocalFile(str(bundle))):
                if migrated:
                    setup.undo_claude()
                raise ValueError("CW-SETUP-OPEN: Open Claude Desktop, Settings, Extensions, and install " + str(bundle))
            setup.select_runtime(info)
            _select_window(panel)
            if migrated:
                qt.QMessageBox.information(panel.content, "Finish the Claude upgrade", "After pressing Install in Claude, fully quit and reopen Claude to stop its old connector process. Your old CADWiz entry is backed up and Undo is available.")
        else:
            values = setup.server_values(info)
            # Retain beta.4's authenticated reconnect for an already-correct entry.
            import tomllib
            path = setup.config_path()
            existing = tomllib.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
            if existing.get("mcp_servers", {}).get("cadwiz") == values and setup.is_selected(info):
                _select_window(panel)
                qt.QMessageBox.information(panel.content, "Codex connection configured", "Open Codex and ask: What’s open in FreeCAD? If it was already open, fully quit and reopen it to load the CADWiz connection. Your existing configuration was kept.")
                return
            text = ("Add CADWiz to Codex on this computer?\n\n"
                    "Only CADWiz’s own connection settings will change. A backup and Undo connection are included. "
                    "Other assistant settings and your models are kept.\n\n"
                    "After approving, fully quit and reopen Codex, then ask what is open in FreeCAD.")
            answer = qt.QMessageBox.question(panel.content, "Connect Codex", text, qt.QMessageBox.Yes | qt.QMessageBox.No)
            if answer != qt.QMessageBox.Yes:
                return
            setup.connect_selected(info)
            _select_window(panel)
            qt.QMessageBox.information(panel.content, "Connection saved", "Fully quit and reopen Codex, then ask: What's open in FreeCAD? The light turns green after that assistant checks in.")
    except Exception as error:
        qt.QMessageBox.warning(panel.content, "CADWiz connection", str(error))


def undo(panel) -> None:
    try:
        from .flatpak_transport import in_sandbox
        if in_sandbox():
            if str(getattr(panel.prefs, "ai_app", "claude")) == "claude":
                panel.QtWidgets.QMessageBox.information(panel.content, "Undo Claude connection",
                    "Remove the CADWiz extension in host Claude Desktop Settings > Extensions, then restart Claude.")
                return
            command = "python3.11 CADWiz/src/integrations/cadwiz_plugin/flatpak_host.py --undo"
            panel.QtWidgets.QApplication.clipboard().setText(command)
            panel.QtWidgets.QMessageBox.information(panel.content, "Host connection undo",
                "Run this copied command in the separately extracted trusted host release folder:\n" + command)
            return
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
        panel.QtWidgets.QMessageBox.warning(panel.content, "Undo connection", str(error))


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
        panel.QtWidgets.QMessageBox.warning(panel.content, "Manual connection", str(error))
