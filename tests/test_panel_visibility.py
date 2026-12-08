"""Exercise the user's hide/reopen actions with a real Qt dock, without a network."""
import os
import unittest
from unittest.mock import patch

from integrations.cadwiz_plugin import addon

try:
    from PySide import QtWidgets
except ImportError:
    QtWidgets = None


@unittest.skipUnless(QtWidgets, "requires FreeCAD's PySide bindings")
class PanelVisibilityTest(unittest.TestCase):
    def test_close_restart_and_explicit_reopen(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        window = QtWidgets.QMainWindow()
        window.show()
        self.addCleanup(window.close)
        state = {}
        with patch.object(addon, "_panel_preferences") as preferences:
            preferences.return_value.GetBool.side_effect = state.get
            preferences.return_value.SetBool.side_effect = state.__setitem__
            with patch("integrations.cadwiz_plugin.runtime_control.load", return_value={"enabled": True}):
                for restarting in (False, True):
                    dock = addon._new_panel_dock(QtWidgets, window)
                    with patch.object(addon, "ensure_dock", return_value=dock):
                        addon.show_panel()
                        app.processEvents()
                        self.assertEqual(dock.isHidden(), restarting)
                        if restarting:
                            dock.toggleViewAction().trigger()
                            self.assertFalse(dock.isHidden())
                            self.assertFalse(state["HiddenByUser"])
                        self.assertTrue(dock.close())
                        addon.show_panel()
                        self.assertTrue(dock.isHidden())
