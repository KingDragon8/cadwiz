# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""FreeCAD runs this when its window starts: add the CADWiz workbench and panel."""
import traceback

import FreeCAD

try:
    from .integrations.cadwiz_plugin.addon import register

    register()
except Exception:  # noqa: BLE001 - FreeCAD must still start
    FreeCAD.Console.PrintError("CADWiz could not start:\n" + traceback.format_exc())
