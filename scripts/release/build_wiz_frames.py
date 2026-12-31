# SPDX-License-Identifier: LGPL-2.1-or-later
"""The panel's and the installer's moving Wiz, from the approved animation.

    python scripts/release/build_wiz_frames.py cadwiz-eye-wake-blink-sleep-original.gif

Every frame is the approved picture itself: only the grey card around the Wiz is taken away, so he
fills his place. Needs Pillow, numpy and scipy; the results are kept in the repository.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "freecad/CADWiz/integrations/cadwiz_plugin/resources"
INSTALLER = ROOT / "scripts/windows/art"
LEFT, TOP, SIDE = 108, 112, 296
RING = (147, 241, 38)                   # the light ring in the gear, open to the card at the bottom
FRAME = 160
#: The installer's pictures: waking up, eyes open, half shut, shut.
INSTALLER_FRAMES = {"wake0": 0, "wake1": 3, "wake2": 6, "open": 13, "half": 21, "shut": 10}


def without_card(picture):
    f = np.asarray(picture.convert("RGB").crop((LEFT, TOP, LEFT + SIDE, TOP + SIDE))).astype(int)
    grey = (f.max(2) - f.min(2) < 14) & (f.min(2) > 196) & (f.max(2) < 238)
    areas, _n = ndimage.label(grey)
    rim = (set(areas[0]) | set(areas[-1]) | set(areas[:, 0]) | set(areas[:, -1])) - {0}
    solid = ndimage.binary_fill_holes(~np.isin(areas, list(rim)))
    areas, n = ndimage.label(solid)
    solid = areas == 1 + int(np.argmax(ndimage.sum(solid, areas, range(1, n + 1))))
    solid = ndimage.binary_erosion(solid)
    y, x = np.ogrid[:SIDE, :SIDE]
    solid |= (x - RING[0]) ** 2 + (y - RING[1]) ** 2 <= RING[2] ** 2
    solid[276:] = False
    whole = Image.fromarray(f.astype("uint8")).convert("RGBA")
    whole.putalpha(Image.fromarray((solid * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.8)))
    return whole


def main():
    source = Path(sys.argv[1])
    gif = Image.open(source)
    frames = []
    for number in range(gif.n_frames):
        gif.seek(number)
        frames.append(without_card(gif))
    strip = Image.new("RGBA", (FRAME * len(frames), FRAME))
    for number, frame in enumerate(frames):
        strip.paste(frame.resize((FRAME, FRAME), Image.LANCZOS), (number * FRAME, 0))
    strip.save(PANEL / "wiz-eyes-strip.png", optimize=True)
    notes = json.loads((PANEL / "wiz-eyes-strip.json").read_text())
    notes.update(frame_size=FRAME, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest().upper(),
                 how_made="scripts/release/build_wiz_frames.py: every frame of the approved GIF; the grey card around the Wiz "
                          "is made see-through, then cropped and scaled with Lanczos; nothing redrawn")
    (PANEL / "wiz-eyes-strip.json").write_text(json.dumps(notes, indent=1) + "\n")
    INSTALLER.mkdir(exist_ok=True)
    for name, number in INSTALLER_FRAMES.items():
        page = Image.new("RGB", (410, 785), "#eaf2fe")          # Inno Setup's own shape for this place
        wiz = frames[number].resize((390, 390), Image.LANCZOS)
        page.paste(wiz, (10, 190), wiz)
        page.save(INSTALLER / f"{name}.bmp")
    frames[13].resize((116, 116), Image.LANCZOS).save(INSTALLER / "small.png")


if __name__ == "__main__":
    main()
