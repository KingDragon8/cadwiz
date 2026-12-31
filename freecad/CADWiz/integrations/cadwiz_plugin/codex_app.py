# SPDX-License-Identifier: LGPL-2.1-or-later
"""The Codex app on this computer: closing it, and opening it on a new chat with the question typed in.

Codex reads its list of connections only when it starts, and a chat keeps the tools it began with.
So CADWiz restarts Codex itself instead of asking the user to (docs/FAILURE-MODES.md, FM-17).
"""
from __future__ import annotations

import sys
from urllib.parse import quote

from . import claude_app

QUESTION = "What's open in FreeCAD?"
#: OpenAI's documented link for a new chat on this computer. The text is typed in, not sent.
NEW_CHAT = "codex://threads/new?prompt=" + quote(QUESTION, safe="")


def is_the_app(path: str) -> bool:
    """Any program of the Codex app's own Windows package (its window is also called ChatGPT).
    Codex in a terminal, and an unrelated ChatGPT, are left alone."""
    parts = path.replace("/", "\\").lower().split("\\")
    return any(folder == "windowsapps" and following.startswith("openai.codex_")
               for folder, following in zip(parts, parts[1:]))


def on_this_system() -> bool:
    """OpenAI makes the Codex app for Windows and Mac. On Linux there is Codex in a terminal."""
    return not sys.platform.startswith("linux")


def running() -> bool:
    if sys.platform == "win32":
        try:
            return bool(claude_app.running_on_windows(is_the_app))
        except Exception:  # noqa: BLE001 - then ask as if it were running: the warning does no harm
            return True
    from .connect_claude import ask_windows
    try:
        return bool(ask_windows("chatgpt")["running"])
    except Exception:  # noqa: BLE001
        return True


def close() -> bool:
    return claude_app.close_app(is_the_app, "Codex")


def takes_link() -> bool:
    """Whether this computer opens codex:// links. Windows reports success even when it does not."""
    if sys.platform == "darwin":
        from .connect_claude import ask_windows
        try:
            return bool(ask_windows("chatgpt")["appid"])
        except Exception:  # noqa: BLE001
            return False
    if sys.platform != "win32":
        return False
    import ctypes
    lookup = ctypes.windll.shlwapi.AssocQueryStringW
    for wanted in (1, 21):                      # the command; or, for a Store-style app, its id
        size = ctypes.c_ulong(1024)
        found = ctypes.create_unicode_buffer(size.value)
        # 0x1000: this is a link, not a kind of file. 0x400: say so when nothing is registered.
        if lookup(0x1400, wanted, "codex", None, found, ctypes.byref(size)) == 0 and found.value:
            if "openwith.exe" not in found.value.lower():
                return True
    return False
