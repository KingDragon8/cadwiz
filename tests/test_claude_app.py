# SPDX-License-Identifier: LGPL-2.1-or-later
"""Is Claude here, can it take our file, and closing it. The Windows cases use real Windows."""
import subprocess
import sys
import time

import pytest

from freecad.CADWiz.integrations.cadwiz_plugin import claude_app

windows = pytest.mark.skipif(sys.platform != "win32", reason="needs real Windows")


@pytest.mark.parametrize("path, expected", [
    (r"C:\Users\Sam\AppData\Local\AnthropicClaude\app-1.2\claude.exe", True),
    (r"C:\Program Files\WindowsApps\Claude_1.2.0.0_x64__pzs8sxrjxfjjc\app\Claude.exe", True),
    (r"C:\Users\Sam\.local\bin\claude.exe", False),                                   # Claude Code
    (r"C:\Users\Sam\AppData\Roaming\Claude\claude-code\2.1\claude.exe", False),       # Claude Code
    (r"C:\Users\Sam\AppData\Local\AnthropicClaude\Update.exe", False),
])
def test_only_the_app_itself_is_ever_closed(path, expected):
    assert claude_app.is_the_app(path) is expected


@windows
def test_windows_closes_the_app_and_leaves_claude_code_running(tmp_path):
    import os
    import shutil
    running = {}
    for folder in ("AnthropicClaude", "claude-code"):
        (tmp_path / folder).mkdir()
        exe = tmp_path / folder / "claude.exe"
        shutil.copyfile(os.path.join(os.environ["SystemRoot"], "System32", "ping.exe"), exe)
        running[folder] = subprocess.Popen([str(exe), "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL)
    try:
        time.sleep(1)
        assert all(p.poll() is None for p in running.values())
        assert claude_app.close() is True
        assert running["AnthropicClaude"].poll() is not None
        assert running["claude-code"].poll() is None
        assert claude_app.close() is True               # nothing left to close
    finally:
        for process in running.values():
            process.kill()


@windows
def test_windows_knows_whether_an_app_takes_the_file():
    """FM-10: with no app for it, opening "succeeds" and shows "Select an app to open this file"."""
    import winreg
    kind = ".cadwiztest"
    assert claude_app.takes_file(".txt") is True
    assert claude_app.takes_file(kind) is False
    keys = [rf"Software\Classes\{kind}", r"Software\Classes\CADWizTest\shell\open\command"]
    try:
        winreg.SetValue(winreg.HKEY_CURRENT_USER, keys[0], winreg.REG_SZ, "CADWizTest")
        winreg.SetValue(winreg.HKEY_CURRENT_USER, keys[1], winreg.REG_SZ, r'"C:\Windows\notepad.exe" "%1"')
        assert claude_app.takes_file(kind) is True
    finally:
        for key in (keys[0], keys[1], r"Software\Classes\CADWizTest\shell\open", r"Software\Classes\CADWizTest\shell", r"Software\Classes\CADWizTest"):
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
