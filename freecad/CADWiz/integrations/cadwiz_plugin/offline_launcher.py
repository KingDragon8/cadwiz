# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""The file AI apps start. It needs nothing but the Python that comes with FreeCAD.

Its name and place are kept from earlier releases, because the Claude extension and
the ChatGPT settings that people already have point here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if not __package__:  # started as a program of its own, outside FreeCAD's window
    from importlib import import_module

    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "CADWiz.integrations.cadwiz_plugin"
    import_module(__package__)


def main() -> None:
    if sys.version_info < (3, 10):
        raise RuntimeError("CW-SETUP-PYTHON: CADWiz needs the Python that comes with FreeCAD 1.1 or newer.")
    from . import server

    if "--check" in sys.argv:
        print(json.dumps({"ok": True, "tools": len(server.build_server().tools), "python": sys.version.split()[0]}))
        return
    server.main()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1) from error
