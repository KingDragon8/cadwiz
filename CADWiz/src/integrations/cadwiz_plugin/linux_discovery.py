# SPDX-License-Identifier: LGPL-2.1-or-later
"""Bounded read-only Linux inventory. Discovery is not compatibility proof."""
from pathlib import Path
import os
import shutil
import subprocess


def _query(args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=3)
        return result.stdout.splitlines() if result.returncode == 0 or args[0] == "dpkg-query" and result.returncode == 1 else []
    except (OSError, subprocess.TimeoutExpired):
        return []


def discover(*, home=None, query=_query, include_paths=False):
    home = Path(home) if home else Path.home()
    records = []
    seen = set()
    def add(route, identity, version="unknown", path=None):
        key = (route, identity)
        if key in seen:
            return
        seen.add(key)
        item = {"route": route, "version": version, "qualification": "not verified"}
        if version != "unknown":
            import re
            match = re.search(r"(\d+)\.(\d+)", version)
            if match and tuple(map(int, match.groups())) < (1, 1):
                item["qualification"] = "below FreeCAD 1.1 minimum"
        if include_paths:
            item["identity"] = identity
            if path:
                item["path"] = str(path)
        records.append(item)

    for line in query(["dpkg-query", "-W", "-f=${Package}\t${Version}\t${Status}\\n", "freecad", "freecad-python3"]):
        fields = line.split("\t")
        if len(fields) == 3 and fields[0] in ("freecad", "freecad-python3") and fields[2] == "install ok installed":
            # Package dependencies are not independent FreeCAD installations.
            add("apt", "freecad", fields[1])
    for scope in ("--user", "--system"):
        for line in query(["flatpak", "list", scope, "--app", "--columns=application,version"]):
            fields = line.split("\t")
            if fields and fields[0] == "org.freecad.FreeCAD":
                add("flatpak", fields[0] + ":" + scope, fields[1] if len(fields) > 1 and fields[1] else "unknown")
    for directory in (home, home / "Downloads", home / "Applications", home / "AppImages", Path("/opt")):
        try:
            for candidate in directory.iterdir():
                if candidate.name.lower().endswith(".appimage") and "freecad" in candidate.name.lower() and candidate.is_file():
                    # Never execute a discovered image. The filename does not prove version.
                    add("appimage", str(candidate.resolve()), path=candidate)
        except OSError:
            continue
    if os.environ.get("APPIMAGE"):
        candidate = Path(os.environ["APPIMAGE"])
        if candidate.is_file():
            add("appimage", str(candidate.resolve()), path=candidate)
    if not any(x["route"] == "apt" for x in records):
        for name in ("freecad", "FreeCAD"):
            binary = shutil.which(name)
            if binary:
                add("native-path", str(Path(binary).resolve()), path=binary)
    return records
