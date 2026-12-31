# SPDX-License-Identifier: LGPL-2.1-or-later
"""Which AI apps are on this computer, and which are open. Reads program names only; nothing is
started, changed or sent (docs/FAILURE-MODES.md, FM-18)."""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

NAMES = {"claude": "Claude", "chatgpt": "Codex"}


def look() -> dict[str, str]:
    """{"claude" or "chatgpt": "open" or "here"}; an app that is not on this computer is left out."""
    from . import claude_app, codex_app
    found = {}
    if sys.platform == "win32":
        packages = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Packages"
        programs = [path for _pid, path in claude_app._windows_processes()]
        here = {"claude": claude_app.installed(), "chatgpt": any(packages.glob("OpenAI.Codex_*"))}
        is_open = {"claude": any(map(claude_app.is_the_app, programs)), "chatgpt": any(map(codex_app.is_the_app, programs))}
    else:
        from .connect_claude import ask_windows
        seen = {app: ask_windows(app) for app in NAMES}
        here = {app: bool(info["appid"]) for app, info in seen.items()}
        is_open = {app: info["running"] for app, info in seen.items()}
    for app in NAMES:
        if is_open[app] or here[app]:
            found[app] = "open" if is_open[app] else "here"
    return found


def in_order(found: dict[str, str]) -> list[str]:
    """The open ones first."""
    return sorted(found, key=lambda app: found[app] != "open")


def sentence(found: dict[str, str]) -> str:
    opened = [NAMES[app] for app in in_order(found) if found[app] == "open"]
    here = [NAMES[app] for app in in_order(found)]
    if len(opened) == 1:
        return f"{opened[0]} is open on this computer. Press the button and CADWiz does the rest."
    if len(opened) > 1:
        return " and ".join(opened) + " are both open. Choose the one you want to use."
    if len(here) == 1:
        return f"You have {here[0]} on this computer. Press the button and CADWiz opens it for you."
    return "You have " + " and ".join(here) + " on this computer. Choose the one you want to use."


class Watch:
    """Looks in the background, so the panel never waits. `found` is None until the first look ends."""

    def __init__(self) -> None:
        self.found: dict[str, str] | None = None
        self._at = -1e9
        self._busy = False

    def now(self) -> dict[str, str] | None:
        if not self._busy and time.monotonic() - self._at > 10:
            self._busy = True
            threading.Thread(target=self._work, name="cadwiz-ai-here", daemon=True).start()
        return self.found

    def _work(self) -> None:
        try:
            self.found = look()
        except Exception:  # noqa: BLE001 - the full list of choices is still there
            self.found = self.found or {}
        self._at, self._busy = time.monotonic(), False
