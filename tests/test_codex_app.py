# SPDX-License-Identifier: LGPL-2.1-or-later
"""Closing only the Codex app, and whether codex:// links open. The Windows cases use real Windows."""
import os
import shutil
import subprocess
import sys
import time

import pytest

from freecad.CADWiz.integrations.cadwiz_plugin import codex_app

windows = pytest.mark.skipif(sys.platform != "win32", reason="needs real Windows")


@pytest.mark.parametrize("path, expected", [
    (r"C:\Program Files\WindowsApps\OpenAI.Codex_26.1.0.0_x64__2p2nqsd0c76g0\app\ChatGPT.exe", True),
    (r"C:\Program Files\WindowsApps\OpenAI.Codex_26.1.0.0_x64__2p2nqsd0c76g0\app\resources\codex.exe", True),
    (r"C:\Program Files\WindowsApps\OpenAI.ChatGPT-Desktop_1.0_x64__abc\app\ChatGPT.exe", False),
    (r"C:\Users\Sam\AppData\Roaming\npm\node_modules\@openai\codex\vendor\codex.exe", False),    # in a terminal
    (r"C:\Program Files\FreeCAD 1.1\bin\python.exe", False),
])
def test_only_the_codex_app_is_ever_closed(path, expected):
    assert codex_app.is_the_app(path) is expected


def test_the_link_types_the_question():
    assert codex_app.NEW_CHAT == "codex://threads/new?prompt=What%27s%20open%20in%20FreeCAD%3F"


@windows
def test_windows_closes_the_app_and_leaves_the_terminal_version_running(tmp_path):
    running = {}
    for folder in ("WindowsApps/OpenAI.Codex_1_x64__2p2nqsd0c76g0", "npm"):
        (tmp_path / folder).mkdir(parents=True)
        exe = tmp_path / folder / "codex.exe"
        shutil.copyfile(os.path.join(os.environ["SystemRoot"], "System32", "ping.exe"), exe)
        running[folder[:3]] = subprocess.Popen([str(exe), "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL)
    try:
        time.sleep(1)
        assert codex_app.running() is True
        assert codex_app.close() is True
        assert running["Win"].poll() is not None and running["npm"].poll() is None
        assert codex_app.running() is False
    finally:
        for process in running.values():
            process.kill()


@windows
def test_windows_knows_whether_codex_links_open():
    import winreg
    root = r"Software\Classes\codex"
    assert codex_app.takes_link() is False
    try:
        winreg.SetValue(winreg.HKEY_CURRENT_USER, root + r"\shell\open\command", winreg.REG_SZ, r'"C:\Windows\notepad.exe" "%1"')
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        assert codex_app.takes_link() is True
    finally:
        for tail in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, root + tail)
