# SPDX-License-Identifier: LGPL-2.1-or-later
"""The two windows fill one screen between them. The Windows case moves real windows."""
import subprocess
import sys
import time

import pytest

from freecad.CADWiz.integrations.cadwiz_plugin import claude_app, side_by_side


@pytest.mark.parametrize("screen, scale", [((0, 0, 1920, 1040), 1.0), ((0, 0, 1366, 728), 1.0), ((-3440, -359, 0, 1041), 1.0),
                                           ((0, 0, 3840, 2080), 2.0), ((0, 0, 800, 600), 1.0)])
def test_they_fill_the_screen_and_never_overlap(screen, scale):
    ours, theirs = side_by_side.split(*screen, scale)
    left, top, right, bottom = screen
    assert ours[0] == left and ours[0] + ours[2] == theirs[0] and theirs[0] + theirs[2] == right
    assert ours[1] == theirs[1] == top and ours[3] == theirs[3] == bottom - top
    assert ours[2] >= theirs[2]


@pytest.mark.skipif(sys.platform != "win32", reason="needs real Windows")
def test_windows_puts_two_real_windows_side_by_side(monkeypatch):
    import ctypes
    from ctypes import wintypes
    script = ("import tkinter as t; r = t.Tk(); r.title('window'); r.geometry('300x200+50+50'); r.update(); "
              "r.state('zoomed'); r.after(60000, r.destroy); r.mainloop()")
    pair = [subprocess.Popen([sys.executable, "-c", script]) for _ in range(2)]
    try:
        def window_of(process):
            monkeypatch.setattr(claude_app, "running_on_windows", lambda _mine: [process.pid])
            until = time.monotonic() + 20
            while time.monotonic() < until:
                found = side_by_side._windows_of(None)
                if found:
                    return found[0]
                time.sleep(0.3)
            raise AssertionError("no window")
        first, second = window_of(pair[0]), window_of(pair[1])
        time.sleep(1)
        assert side_by_side.arrange(first, None) is True
        time.sleep(1)
        boxes = []
        for window in (first, second):
            box = wintypes.RECT()
            ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(wintypes.HWND(window), 9, ctypes.byref(box), ctypes.sizeof(box))
            boxes.append((box.left, box.top, box.right, box.bottom))
        ours, theirs = boxes
        assert ours[0] < theirs[0] and abs(ours[2] - theirs[0]) <= 2, boxes
        assert abs(ours[1] - theirs[1]) <= 2 and abs(ours[3] - theirs[3]) <= 2, boxes
    finally:
        for process in pair:
            process.kill()
