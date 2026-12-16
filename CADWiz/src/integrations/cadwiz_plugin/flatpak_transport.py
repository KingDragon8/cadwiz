# SPDX-License-Identifier: LGPL-2.1-or-later
"""FreeCAD Flatpak's private rendezvous; no permission overrides or host spawn."""
from __future__ import annotations
import os
import sys
from pathlib import Path

APP_ID = "org.freecad.FreeCAD"


def in_sandbox() -> bool:
    return sys.platform.startswith("linux") and os.environ.get("FLATPAK_ID") == APP_ID


def selected_host() -> bool:
    return sys.platform.startswith("linux") and os.environ.get("CADWIZ_FLATPAK") == "1"


def app_data() -> Path:
    root = Path.home() / ".var/app" / APP_ID / "data"
    if in_sandbox():
        xdg = Path(os.environ.get("XDG_DATA_HOME", ""))
        if not xdg.is_absolute() or xdg.resolve() != root.resolve():
            raise ValueError("CW-SETUP-FLATPAK-PATH: Unexpected Flatpak app data location.")
    return root.resolve()


def state_dir() -> Path:
    path = app_data() / "CADWiz/plugin"
    # Refuse links escaping the app-private directory.
    if not path.resolve().is_relative_to(app_data()):
        raise ValueError("CW-SETUP-FLATPAK-PATH: Linked bridge directory is outside Flatpak app data.")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def offer(context: dict, version: str) -> None:
    import json
    from .install_setup import VERSION, atomic_write, runtime_identity
    if not in_sandbox() or context.get("route") != "flatpak":
        raise ValueError("CW-SETUP-FLATPAK: Unsupported sandbox.")
    root = app_data()
    profile, addon = Path(context["profile"]), Path(context["addon"])
    if not profile.resolve().is_relative_to(root) or not addon.resolve().is_relative_to(profile.resolve() / "Mod"):
        raise ValueError("CW-SETUP-FLATPAK-PATH: CADWiz must be installed in the Flatpak FreeCAD profile.")
    identity = runtime_identity(context)
    record = dict(context, version=VERSION, freecad_version=version, installation_id=identity)
    atomic_write(state_dir() / "offers" / (identity + ".json"), json.dumps(record))
