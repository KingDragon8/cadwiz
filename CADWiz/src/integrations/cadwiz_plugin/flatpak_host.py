# SPDX-License-Identifier: LGPL-2.1-or-later
"""Explicit host-side setup for the authenticated FreeCAD Flatpak connection."""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from integrations.cadwiz_plugin import install_setup as setup, flatpak_transport as transport


def connect(mode: str) -> dict:
    if transport.in_sandbox() or Path("/.flatpak-info").exists() or not sys.platform.startswith("linux"):
        raise ValueError("Run this command on the Linux host, outside Flatpak.")
    if sys.version_info[:2] != (3, 11):
        raise ValueError("CW-SETUP-PYTHON: A host Python 3.11 compatible with the offline helper is required.")
    # No extension is launched from the sandbox; explicit host mode scopes discovery.
    os.environ["CADWIZ_FLATPAK"] = "1"
    selected = json.loads((transport.state_dir() / "selected-window.json").read_text())
    identity = selected.get("installation_id", "")
    if not isinstance(identity, str) or len(identity) != 24 or any(c not in "0123456789abcdef" for c in identity):
        raise ValueError("Press Connect in the intended Flatpak FreeCAD window first.")
    os.environ["CADWIZ_FLATPAK_INSTALLATION"] = identity
    info = json.loads((transport.state_dir() / "offers" / (identity + ".json")).read_text())
    sandbox_addon, profile = Path(info["addon"]).resolve(), Path(info["profile"]).resolve()
    addon = Path(__file__).resolve().parents[3]
    if addon.is_relative_to(transport.app_data()):
        raise ValueError("CW-SETUP-FLATPAK: Run setup from the separately extracted trusted host CADWiz release, not from sandbox app data.")
    if (info.get("route") != "flatpak" or info.get("version") != setup.VERSION
            or info.get("installation_id") != identity or setup.runtime_identity(info) != identity
            or not profile.is_relative_to(transport.app_data())
            or not sandbox_addon.is_relative_to(profile / "Mod")
            or tuple(map(int, info["freecad_version"].split(".")[:2])) < (1, 1)):
        raise ValueError("CW-SETUP-FLATPAK-PATH: The selected installation does not match this installed CADWiz.")
    launcher = addon / "src/integrations/cadwiz_plugin/offline_launcher.py"
    result = subprocess.run([sys.executable, "-I", str(launcher), "--check"],
                            capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise ValueError("CW-SETUP-HELPER: " + result.stderr.strip())
    from integrations.cadwiz_plugin.offline_launcher import prepare
    prepare(addon)
    from integrations.cadwiz_plugin import server
    if server._selected_window() != selected or not server._bridge() or server._selected_window() != selected:
        raise ValueError("FreeCAD selection changed during verification. Press Connect again.")
    # The host never imports or executes from the sandbox-writable add-on.
    info["sandbox_addon"] = str(sandbox_addon)
    info["addon"] = str(addon)
    info["python"] = str(Path(sys.executable).resolve())
    if mode == "codex-cli":
        info["client_app"] = "codex_cli"
    if mode in ("codex", "codex-cli"):
        setup.connect_selected(info)
    else:
        bundle = addon / "Resources/CADWiz.mcpb"
        if not bundle.is_file():
            raise ValueError("The Claude extension is missing.")
        setup.select_runtime(info)
    return {"route": "flatpak", "installation_id": identity, "authenticated_bridge": True,
            "assistant": mode, "bundle": str(addon / "Resources/CADWiz.mcpb") if mode == "claude" else None}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--connect", choices=("claude", "codex", "codex-cli"))
    options.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    try:
        if args.undo:
            if transport.in_sandbox() or Path("/.flatpak-info").exists():
                raise ValueError("Run undo outside Flatpak.")
            receipt = json.loads((setup.data_dir() / "codex-undo.json").read_text())
            if receipt.get("installed", {}).get("env", {}).get("CADWIZ_FLATPAK") != "1":
                raise ValueError("The current saved Codex connection is not the Flatpak connection.")
            setup.disconnect()
            print("Previous Codex configuration restored. Restart Codex.")
        else:
            result = connect(args.connect)
            print(json.dumps(result, indent=2))
            print("Restart your assistant." if args.connect != "claude" else
                  "Install the displayed MCPB in Claude Desktop Settings > Extensions, then restart Claude.")
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
