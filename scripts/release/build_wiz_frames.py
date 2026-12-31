# SPDX-License-Identifier: LGPL-2.1-or-later
"""The panel's and the installer's moving Wiz, from the owner's approved originals.

    python scripts/release/build_wiz_frames.py APPROVED_ORIGINALS_FOLDER

The Wiz is reference-open-eyes.png (the silver gear) with the grey card behind him taken away. For
each moment of the approved animation only his two eyes are replaced by that moment's eyes; nothing
is redrawn. Needs Pillow, numpy and scipy; the results are kept in the repository.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "freecad/CADWiz/integrations/cadwiz_plugin/resources"
INSTALLER = ROOT / "scripts/windows/art"
STILL, MOVING = "reference-open-eyes.png", "cadwiz-eye-wake-blink-sleep-original.gif"
PLACE = (1098, 562, 1986, 1477)         # the Wiz in the still, at twice its size
RING, FLOOR = (434, 780, 120), 886      # the light ring in the gear, open to the card at the bottom
EYES = ((327, 583), (544, 583))         # in the still
MOVING_EYES = ((225.5, 294), (285.5, 294))
EYE, MOVING_EYE = 91, 32.5              # how far an eye reaches from its middle
OPEN, SHUT = 13, 10
NO_EYES = (0, 1, 2, 42, 43, 44)         # he sleeps with his eyes shut instead
FRAME = 160
INSTALLER_FRAMES = {"open": OPEN, "drowsy": 5, "half": 8, "shut": SHUT}
EYES_ONLY = (105, 390, 300, 490)       # CADWiz.iss lays these over the whole picture


def the_wiz(still):
    whole = still.convert("RGB")
    whole = whole.resize((whole.width * 2, whole.height * 2), Image.LANCZOS).crop(PLACE)
    f = np.asarray(whole).astype(int)
    grey = (f.max(2) - f.min(2) < 14) & (f.min(2) > 190) & (f.max(2) < 240)
    areas, _n = ndimage.label(grey)
    rim = (set(areas[0]) | set(areas[-1]) | set(areas[:, 0]) | set(areas[:, -1])) - {0}
    areas, n = ndimage.label(ndimage.binary_fill_holes(~np.isin(areas, list(rim))))
    solid = ndimage.binary_erosion(areas == 1 + int(np.argmax(ndimage.sum(areas > 0, areas, range(1, n + 1)))), iterations=2)
    y, x = np.ogrid[:f.shape[0], :f.shape[1]]
    solid |= ((x - RING[0]) ** 2 + (y - RING[1]) ** 2 <= RING[2] ** 2) & (y < FLOOR)
    whole = whole.convert("RGBA")
    whole.putalpha(Image.fromarray((solid * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.3)))
    square = Image.new("RGBA", (924, 924))
    square.paste(whole, (18, 6))
    return square


def with_eyes(wiz, moment):
    out, scale = wiz.copy(), EYE / MOVING_EYE
    for (x, y), (mx, my) in zip(EYES, MOVING_EYES):
        reach = MOVING_EYE + 1
        eye = moment.crop([round(v * 8) for v in (mx - reach, my - reach, mx + reach, my + reach)])
        side = round(2 * reach * scale)
        eye = eye.resize((side, side), Image.LANCZOS)
        mask = Image.new("L", (side, side))
        ImageDraw.Draw(mask).ellipse((side / 2 - EYE, side / 2 - EYE, side / 2 + EYE, side / 2 + EYE), fill=255)
        out.paste(eye, (18 + x - side // 2, 6 + y - side // 2), mask.filter(ImageFilter.GaussianBlur(1.5)))
    return out


def main():
    folder = Path(sys.argv[1])
    wiz = the_wiz(Image.open(folder / STILL))
    gif = Image.open(folder / MOVING)

    def moment(number):
        gif.seek(SHUT if number in NO_EYES else number)
        frame = gif.convert("RGB")
        return frame.resize((frame.width * 8, frame.height * 8), Image.BICUBIC)
    frames = [wiz if n in (OPEN, 9, 11, 14, 15) else with_eyes(wiz, moment(n)) for n in range(gif.n_frames)]
    strip = Image.new("RGBA", (FRAME * len(frames), FRAME))
    for number, frame in enumerate(frames):
        strip.paste(frame.resize((FRAME, FRAME), Image.LANCZOS), (number * FRAME, 0))
    strip.save(PANEL / "wiz-eyes-strip.png", optimize=True)
    notes = json.loads((PANEL / "wiz-eyes-strip.json").read_text())
    notes.update(frame_size=FRAME, source="docs/characters/wiz-logo/approved-originals/" + STILL + " and " + MOVING,
                 source_sha256=" ".join(hashlib.sha256((folder / name).read_bytes()).hexdigest().upper() for name in (STILL, MOVING)),
                 how_made="scripts/release/build_wiz_frames.py: the approved still without its grey card; in each frame only "
                          "the eyes come from the approved GIF; nothing redrawn")
    (PANEL / "wiz-eyes-strip.json").write_text(json.dumps(notes, indent=1) + "\n")
    INSTALLER.mkdir(exist_ok=True)
    for name, number in INSTALLER_FRAMES.items():
        page = Image.new("RGB", (410, 785), "#eaf2fe")          # Inno Setup's own shape for this place
        big = frames[number].resize((390, 390), Image.LANCZOS)
        page.paste(big, (10, 190), big)
        (page if number == OPEN else page.crop(EYES_ONLY)).save(INSTALLER / f"{name}.bmp")
    frames[OPEN].resize((116, 116), Image.LANCZOS).save(INSTALLER / "small.png")


if __name__ == "__main__":
    main()
