# SPDX-License-Identifier: LGPL-2.1-or-later
"""Click through the real Setup window on a disposable Windows computer, as a customer does.

    python scripts/ci/windows_installer_by_hand.py CADWiz-Setup.exe OUTPUT

One press on Install, one on Finish; then FreeCAD must open with the CADWiz panel in it. Pictures
of every step are kept, and the Wiz must move. CI only: it installs for the current user.
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

from PIL import ImageChops, ImageGrab

user = ctypes.WinDLL("user32") if sys.platform == "win32" else None


def text_of(window):
    words = ctypes.create_unicode_buffer(512)
    user.SendMessageW(wintypes.HWND(window), 0x000D, 512, words)
    return words.value


def children(window=None):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(child, _extra):
        if user.IsWindowVisible(wintypes.HWND(child)):
            found.append(child)
        return True
    user.EnumChildWindows(wintypes.HWND(window) if window else None, each, 0) if window else user.EnumWindows(each, 0)
    return found


def wait(what, find, seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        found = find()
        if found:
            return found
        time.sleep(0.5)
    ImageGrab.grab().save(OUT / "stuck.png")
    raise SystemExit(f"FAIL: {what} did not come; the windows are {[text_of(w) for w in children() if text_of(w)]}")


def button(words):
    for window in children():
        if text_of(window) == "Setup - CADWiz":
            for child in children(window):
                if text_of(child).replace("&", "") == words:
                    return window, child
    return None


def main():
    global OUT
    assert os.environ.get("CI") == "true", "CI only"
    setup, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(setup)])
    window, install = wait("the Install button", lambda: button("Install CADWiz"), 60)
    box = wintypes.RECT()
    user.GetWindowRect(wintypes.HWND(window), ctypes.byref(box))
    place = (box.left, box.top, box.right, box.bottom)
    seen = []
    for number in range(50):                     # ten seconds of the Wiz
        seen.append(ImageGrab.grab(place))
        time.sleep(0.2)
    seen[0].save(OUT / "1-welcome.png")
    seen[-1].save(OUT / "1-welcome-later.png")
    moves = sum(ImageChops.difference(a, b).getbbox() is not None for a, b in zip(seen, seen[1:]))
    blink = max(seen, key=lambda p: sum(ImageChops.difference(p, seen[-1]).convert("L").histogram()[24:]))
    blink.save(OUT / "1-welcome-blink.png")
    # The place where only the light card is must keep its colour: no flash while he blinks
    corner = [p.getpixel((30, p.height // 3)) for p in seen]
    assert max(max(abs(a - b) for a, b in zip(c, corner[0])) for c in corner) < 12, "the picture flashes"
    from PIL import Image
    sheet = Image.new("RGB", (5 * 190, 4 * 190))
    for number, picture in enumerate(seen[:40:2]):
        sheet.paste(picture.crop((8, 110, 198, 300)), (number % 5 * 190, number // 5 * 190))
    sheet.save(OUT / "1-the-wiz-over-time.png")
    user.PostMessageW(wintypes.HWND(install), 0x00F5, 0, 0)
    window, finish = wait("the Finish button", lambda: button("Finish"), 180)
    time.sleep(2)
    ImageGrab.grab(place).save(OUT / "2-finished.png")
    user.PostMessageW(wintypes.HWND(finish), 0x00F5, 0, 0)
    wait("FreeCAD", lambda: [w for w in children() if text_of(w).startswith("FreeCAD")], 180)
    time.sleep(45)
    ImageGrab.grab().save(OUT / "3-freecad.png")
    installed = list(Path(os.environ["APPDATA"]).glob("FreeCAD/**/Mod/CADWiz/package.xml"))
    assert installed, "CADWiz is not in FreeCAD's add-on folder"
    assert moves >= 3, f"the Wiz stands still ({moves} changes)"
    print(f"PASS: one press on Install, one on Finish; FreeCAD opened; the Wiz moved {moves} times")


if __name__ == "__main__":
    main()
