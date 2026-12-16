# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fast panel startup; offline verification runs outside the window thread."""
from __future__ import annotations
import threading
import os
import sys
import subprocess
from pathlib import Path
from . import install_setup

status = {"code": "CW-SETUP-CHECKING", "message": "Checking the local connection setup…"}
installation_warning = ""
current_runtime = None


def runtime_candidates(home: Path, route: str) -> list[Path]:
    if route == "appimage":
        # The connector is independent of FreeCAD. Never save a temporary
        # AppImage mount as an assistant executable.
        paths = [Path("/usr/bin/python3.11"), Path("/usr/local/bin/python3.11")]
        # AppImage prepends its own PATH. Probe every absolute host candidate,
        # excluding both FUSE mounts and extract-and-run AppImage directories.
        for directory in os.environ.get("PATH", "").split(os.pathsep):
            if directory and Path(directory).is_absolute():
                candidate = Path(directory) / "python3.11"
                if candidate.is_file():
                    paths.append(candidate)
        appdir = os.environ.get("APPDIR", "")
        mount = Path(appdir).resolve() if appdir and Path(appdir).is_absolute() else home.resolve()
        def stable(p):
            real = p.resolve()
            return (not real.is_relative_to(mount) and not str(real).startswith(("/tmp/.mount_", "/tmp/appimage_extracted")))
        return list(dict.fromkeys(p.resolve() for p in paths if stable(p)))
    paths = [home / "bin/python.exe", home / "bin/python", home / "Resources/bin/python",
             home / "Contents/Resources/bin/python", home / "bin/python3"]
    if sys.platform.startswith("linux"):
        paths += [Path("/usr/bin/python3.11"), Path("/usr/bin/python3")]
    return list(dict.fromkeys(p.resolve() for p in paths))


def start(freecad) -> None:
    version = ".".join(str(x) for x in freecad.Version()[:3])
    home = Path(freecad.getHomePath())
    addon = Path(__file__).resolve().parents[3]
    user_data = Path(freecad.getUserAppDataDir())
    context = install_setup.installation_context(freecad)
    route = context["route"]

    def worker():
        global status, installation_warning, current_runtime
        current_runtime = None
        try:
            from .doctor import reconciliation_warning
            installation_warning = reconciliation_warning(user_data)
        except Exception:
            installation_warning = "Installation check unavailable; use Check Installation."
        try:
            if tuple(map(int, version.split(".")[:2])) < (1, 1):
                raise ValueError("CW-SETUP-FREECAD: FreeCAD 1.1 or newer is required.")
            if route == "flatpak":
                from .flatpak_transport import offer
                offer(context, version)
                status = {"code": "CW-SETUP-FLATPAK-HOST", "message":
                          "Flatpak detected. Press Connect, then run the displayed host setup command. "
                          "No sandbox permissions or assistant settings have been changed."}
                return
            # Do not publish an unverified interpreter or change assistant settings
            # until the offline dependency check succeeds.
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            launcher = addon / "src/integrations/cadwiz_plugin/offline_launcher.py"
            env = dict(os.environ)
            if route == "appimage":
                for key in ("APPIMAGE", "APPDIR", "PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH"):
                    env.pop(key, None)
            errors = []
            for python in runtime_candidates(home, route):
                if not python.is_file():
                    continue
                try:
                    checked = subprocess.run([str(python), str(launcher), "--check"],
                                             capture_output=True, text=True, timeout=60,
                                             creationflags=flags, env=env)
                    if checked.returncode == 0:
                        break
                    errors.append(checked.stderr.strip())
                except (OSError, subprocess.TimeoutExpired) as error:
                    errors.append(str(error))
            else:
                raise ValueError("CW-SETUP-PYTHON: No verified host-compatible offline helper. "
                                 + next((e for e in errors if e), "Use the advanced installer."))
            info = install_setup.record_runtime(addon, python, version, profile=user_data,
                route=route, installation=Path(context["installation"]), select=False)
            current_runtime = info
            status = install_setup.repair_owned(info)
        except Exception as error:
            status = {"code": "CW-SETUP-CHECK", "message": str(error)}
    threading.Thread(target=worker, name="cadwiz-local-check", daemon=True).start()
