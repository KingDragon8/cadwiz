# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""The CADWiz shortcut: one click opens FreeCAD and the user's assistant app together
(founder, 2026-10-23: "one CADWiz shortcut ... that opens FreeCAD and my assistant
app together").

The installer's shortcut runs this with FreeCAD's own windowless Python:

    <FreeCAD>\\bin\\pythonw.exe <CADWiz>\\freecad\\CADWiz\\integrations\\cadwiz_plugin\\launch.py

so no console window flashes. It starts FreeCAD (unless it is already running),
then makes sure the assistant chosen at the top of the panel is open -- the same
look-up and open the panel's Connect button uses (`connect_claude`), and the same
rule: an app that is already running is left alone, and nothing is ever closed.
"Whichever I have open" opens nothing when one is running, else Claude Desktop,
else the ChatGPT app.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

if not __package__:  # started as a program of its own, outside FreeCAD's window
    from importlib import import_module

    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "CADWiz.integrations.cadwiz_plugin"
    import_module(__package__)

from .connect_claude import APPS, NO_WINDOW, ask_windows, open_app  # noqa: E402


def freecad_exe() -> Path:
    """freecad.exe beside the Python running this (the shortcut uses FreeCAD's own)."""
    python = Path(sys.executable).resolve()
    if sys.platform == 'darwin':
        for parent in python.parents:
            if parent.suffix == '.app':
                return parent / 'Contents/MacOS/FreeCAD'
        raise FileNotFoundError('Run the shortcut using the installed FreeCAD app Python.')
    return python.with_name('freecad.exe' if sys.platform == 'win32' else 'freecad')


def freecad_running() -> bool:
    if sys.platform != 'win32':
        done = subprocess.run(['ps', '-A', '-o', 'comm='], capture_output=True, text=True, timeout=10)
        if done.returncode:
            raise OSError('Cannot inspect running FreeCAD instances; refusing to launch a duplicate.')
        return any(Path(line.strip()).name.lower() in ('freecad', 'freecad.exe') for line in done.stdout.splitlines())
    done = subprocess.run(["tasklist", "/FI", "IMAGENAME eq freecad.exe", "/NH"], capture_output=True, text=True,
                          timeout=10, creationflags=NO_WINDOW)
    if done.returncode:
        raise OSError('Cannot inspect running FreeCAD instances; refusing to launch a duplicate.')
    return "freecad.exe" in done.stdout.lower()


def chosen_app() -> str:
    try:
        from .preferences_store import load

        return load().ai_app
    except Exception:  # noqa: BLE001 - no preferences yet: "whichever I have open"
        return "auto"


def open_assistant(choice: str, ask: Callable[[str], dict[str, Any]] = ask_windows,
                   opener: Callable[[str], None] = open_app) -> str:
    """Open the chosen app unless it (or, for "auto", either) is already running.
    Returns what happened: 'running:<app>', 'opened:<app>' or 'none'."""
    if choice == 'codex_cli':
        # CLI preference is independent of desktop applications. Leave its terminal alone.
        return 'none'
    candidates = list(APPS) if choice not in APPS else [choice]
    found = {}
    for app in candidates:
        try:
            found[app] = ask(app)
        except Exception:  # noqa: BLE001 - not knowing is treated as not running
            found[app] = {"running": False, "appid": ""}
    for app in candidates:
        if found[app].get("running"):
            return f"running:{app}"
    for app in candidates:
        if found[app].get("appid"):
            opener(found[app]["appid"])
            return f"opened:{app}"
    return "none"


def main(start: Callable[[list[str]], Any] = subprocess.Popen) -> int:
    if not freecad_running():
        exe = freecad_exe()
        start([str(exe)])
    open_assistant(chosen_app())
    return 0


if __name__ == "__main__":
    sys.exit(main())
