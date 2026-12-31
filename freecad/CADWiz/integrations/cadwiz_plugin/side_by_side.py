# SPDX-License-Identifier: LGPL-2.1-or-later
"""FreeCAD on the left and the AI app on the right of one screen, when CADWiz opens the AI app.

Windows only: elsewhere an app may not move another app's window without a special permission,
and CADWiz does not ask for one.
"""
from __future__ import annotations

import sys
from typing import Any, Callable

#: FreeCAD also holds the CADWiz panel, so it gets the larger part.
FREECAD_SHARE = 0.62
#: An AI app narrower than this hides its own text.
LEAST_AI_WIDTH = 480


def split(left: int, top: int, right: int, bottom: int, scale: float = 1.0) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
    """(x, y, width, height) of FreeCAD, then of the AI app: together exactly the free part of the screen."""
    whole = right - left
    ai = min(max(round(whole * (1 - FREECAD_SHARE)), round(LEAST_AI_WIDTH * scale)), whole // 2)
    return (left, top, whole - ai, bottom - top), (right - ai, top, ai, bottom - top)


def _windows_of(is_mine: Callable[[str], bool]) -> list[int]:
    """The app's real windows, largest first: in sight or minimized, with a title, owned by no other."""
    import ctypes
    from ctypes import wintypes
    from . import claude_app
    user = ctypes.WinDLL("user32")
    user.GetWindow.restype = wintypes.HWND
    user.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    mine, found = set(claude_app.running_on_windows(is_mine)), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(window, _extra):
        pid, box, hidden = wintypes.DWORD(), wintypes.RECT(), wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(pid))
        if pid.value in mine and user.IsWindowVisible(wintypes.HWND(window)) and not user.GetWindow(window, 4) \
                and user.GetWindowTextLengthW(wintypes.HWND(window)):
            ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(wintypes.HWND(window), 14, ctypes.byref(hidden), 4)
            user.GetWindowRect(wintypes.HWND(window), ctypes.byref(box))
            if not hidden.value:
                found.append(((box.right - box.left) * (box.bottom - box.top), window))
        return True

    user.EnumWindows(each, 0)
    return [window for _size, window in sorted(found, reverse=True)]


def _place(window: int, x: int, y: int, width: int, height: int) -> None:
    import ctypes
    from ctypes import wintypes
    user, handle = ctypes.WinDLL("user32"), wintypes.HWND(window)
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
    user.ShowWindow(handle, 9)                       # out of full size or minimized, else it cannot be sized
    outer, seen = wintypes.RECT(), wintypes.RECT()
    user.SetWindowPos(handle, None, x, y, width, height, 0x0014)
    user.GetWindowRect(handle, ctypes.byref(outer))
    # Windows draws a see-through edge around a window; without this there would be gaps
    if ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(handle, 9, ctypes.byref(seen), ctypes.sizeof(seen)) == 0:
        a, b, c, d = seen.left - outer.left, seen.top - outer.top, outer.right - seen.right, outer.bottom - seen.bottom
        if all(0 <= edge < 40 for edge in (a, b, c, d)):
            user.SetWindowPos(handle, None, x - a, y - b, width + a + c, height + b + d, 0x0014)


def arrange(freecad_window: int, is_ai: Callable[[str], bool]) -> bool:
    """True when both windows were there and placed, on the screen FreeCAD is on."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    others = _windows_of(is_ai)
    if not others:
        return False

    class Screen(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("all", wintypes.RECT), ("free", wintypes.RECT), ("flags", wintypes.DWORD)]
    user = ctypes.WinDLL("user32")
    user.MonitorFromWindow.restype = wintypes.HMONITOR
    user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
    screen = Screen(size=ctypes.sizeof(Screen))
    user.GetMonitorInfoW(user.MonitorFromWindow(freecad_window, 2), ctypes.byref(screen))
    free = screen.free
    scale = user.GetDpiForWindow(wintypes.HWND(freecad_window)) / 96 or 1.0
    ours, theirs = split(free.left, free.top, free.right, free.bottom, scale)
    _place(freecad_window, *ours)
    _place(others[0], *theirs)
    return True


class WhenItOpens:
    """An app takes a while to show its window, and then puts it where it was last time. So this
    waits for it, places both, and places them once more."""

    def __init__(self, QtCore: Any, window: Any, app: str) -> None:
        from . import claude_app, codex_app
        self.window, self.placed, self.looks = window, 0, 0
        self.is_ai = codex_app.is_the_app if app == "chatgpt" else claude_app.is_the_app
        self.timer = QtCore.QTimer(window)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self._look)
        self.timer.start()

    def _look(self) -> None:
        self.looks += 1
        try:
            self.placed += arrange(int(self.window.winId()), self.is_ai)
        except Exception:  # noqa: BLE001 - a window that will not move is no reason to stop
            self.timer.stop()
        if self.placed >= 3 or self.looks > 60:
            self.timer.stop()


def follow(panel: Any, app: str) -> None:
    if sys.platform != "win32" or app not in ("claude", "chatgpt") or getattr(panel.prefs, "ai_beside", "beside") != "beside":
        return
    from importlib import import_module
    panel.side_by_side = WhenItOpens(panel.QtCore, import_module("FreeCADGui").getMainWindow(), app)
