# SPDX-License-Identifier: LGPL-2.1-or-later
"""The Claude app on this computer: is it here, can it open our file, and closing it.

Asking Windows to open a file "succeeds" even when no app takes that kind of file: it shows
"Select an app to open this file" instead. So this looks first (docs/FAILURE-MODES.md, FM-10).
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

DOWNLOAD = "https://claude.ai/download"


def takes_file(extension: str = ".mcpb") -> bool:
    """Whether Windows has an app for this kind of file. Elsewhere the system tells us on opening."""
    if sys.platform != "win32":
        return True
    import ctypes
    lookup = ctypes.windll.shlwapi.AssocQueryStringW
    for wanted in (1, 21):                      # the command; or, for a Store-style app, its id
        size = ctypes.c_ulong(1024)
        found = ctypes.create_unicode_buffer(size.value)
        # 0x400: say so when nothing is registered, instead of naming the "Select an app" window
        if lookup(0x400, wanted, extension, None, found, ctypes.byref(size)) == 0 and found.value:
            if "openwith.exe" not in found.value.lower():
                return True
    return False


def installed() -> bool:
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return (local / "AnthropicClaude/claude.exe").is_file() or any((local / "Packages").glob("Claude_*"))
    if sys.platform == "darwin":
        return any((base / "Claude.app").is_dir() for base in (Path("/Applications"), Path.home() / "Applications"))
    return True


def is_the_app(path: str) -> bool:
    """The Claude app itself. Claude Code is also called claude.exe and must be left alone."""
    parts = path.replace("/", "\\").lower().split("\\")
    if parts[-1] != "claude.exe":
        return False
    return "anthropicclaude" in parts or any(
        folder == "windowsapps" and following.startswith("claude_") for folder, following in zip(parts, parts[1:]))


def _windows_processes() -> list[tuple[int, str]]:
    import ctypes
    from ctypes import wintypes
    kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    ids, used = (wintypes.DWORD * 8192)(), wintypes.DWORD()
    psapi.EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(used))
    found = []
    for pid in ids[:used.value // ctypes.sizeof(wintypes.DWORD)]:
        handle = kernel.OpenProcess(0x1000, False, pid)             # may only read its name
        if not handle:
            continue
        name, size = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
        if kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
            found.append((pid, name.value))
        kernel.CloseHandle(handle)
    return found


def _end_windows_process(pid: int) -> None:
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x0001, False, pid)
    if handle:
        kernel.TerminateProcess(handle, 0)
        kernel.CloseHandle(handle)


def close(wait_s: float = 8.0) -> bool:
    """Close the Claude app, so it starts again without the old connection."""
    return close_app(is_the_app, "Claude", wait_s)


def running_on_windows(is_mine: Callable[[str], bool]) -> list[int]:
    return [pid for pid, path in _windows_processes() if is_mine(path)]


def close_app(is_mine: Callable[[str], bool], mac_name: str, wait_s: float = 8.0) -> bool:
    """True when the app is not running afterwards; False when that failed or cannot be told.
    Closing its window is not enough: these apps stay running beside the clock."""
    try:
        if sys.platform == "win32":
            def running():
                return running_on_windows(is_mine)
            def stop():
                for pid in running():
                    _end_windows_process(pid)
        elif sys.platform == "darwin":
            mine = ["-U", str(os.getuid()), "-x", mac_name]
            def running():
                return subprocess.run(["/usr/bin/pgrep", *mine], capture_output=True, check=False, timeout=5).stdout.split()
            def stop():
                subprocess.run(["/usr/bin/pkill", *mine], capture_output=True, check=False, timeout=5)
        else:
            return False
        if not running():
            return True
        stop()
        until = time.monotonic() + wait_s
        while time.monotonic() < until:
            if not running():
                return True
            time.sleep(0.2)
    except Exception:  # noqa: BLE001 - the user is then asked to restart instead
        pass
    return False
