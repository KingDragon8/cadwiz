"""Isolated real-Qt regression; no FreeCAD GUI or owner settings are opened.

Run with FreeCAD's bundled Python. Sketch state is injected; this does not
claim an actual Sketcher or macOS acceptance test.
"""
import importlib.util
import json
import os
from pathlib import Path
import sys
import subprocess
import tempfile
from types import ModuleType, SimpleNamespace
import unittest

runtime = Path(sys.executable).resolve().parent
sys.path[:0] = [str(runtime / 'Lib/site-packages'), str(runtime.parent / 'Ext')]
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
try:
    from PySide import QtCore, QtGui, QtWidgets
except ImportError:
    # Qt6 is bundled on Windows; other native runners may expose Qt5.
    try:
        from PySide6 import QtCore, QtGui, QtWidgets
    except ImportError:
        from PySide2 import QtCore, QtGui, QtWidgets
    package = ModuleType('PySide')
    package.QtCore, package.QtGui, package.QtWidgets = QtCore, QtGui, QtWidgets
    sys.modules['PySide'] = package
    for name, value in [('QtCore', QtCore), ('QtGui', QtGui), ('QtWidgets', QtWidgets)]:
        sys.modules['PySide.' + name] = value

root = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('CADWiz.integrations.cadwiz_plugin.panel_host', root / 'freecad/CADWiz/integrations/cadwiz_plugin/panel_host.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
saved = []
slim = ModuleType('CADWiz.integrations.cadwiz_plugin.slim_panel')
slim._save_settings = lambda settings: saved.append(json.loads(json.dumps(settings)))
view = ModuleType('CADWiz.integrations.cadwiz_plugin.view_link')
editing = False
view.sketch_in_edit = lambda gui: editing
for name in ('CADWiz', 'CADWiz.integrations', 'CADWiz.integrations.cadwiz_plugin'):
    sys.modules[name] = ModuleType(name)
    sys.modules[name].__path__ = []
sys.modules[slim.__name__] = slim
sys.modules[view.__name__] = view
sys.modules['FreeCADGui'] = ModuleType('FreeCADGui')
app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        global editing
        editing = False
        self.window = QtWidgets.QMainWindow()
        self.window.resize(1280, 720)
        self.window.setCentralWidget(QtWidgets.QMdiArea())
        self.native = QtWidgets.QToolBar('Native', self.window)
        self.native.setObjectName('Native')
        self.native.addAction('Native action')
        self.window.addToolBar(QtCore.Qt.BottomToolBarArea, self.native)
        self.tasks = QtWidgets.QDockWidget('Tasks', self.window)
        self.tasks.setObjectName('Tasks')
        self.tasks.setWidget(QtWidgets.QLabel('Tasks'))
        self.window.addDockWidget(QtCore.Qt.RightDockWidgetArea, self.tasks)
        self.window.show()

    def host(self, settings=None):
        dock = QtWidgets.QDockWidget('CADWiz', self.window)
        dock.setObjectName('AI_FreeCAD_Status_Dock')
        full = QtWidgets.QWidget()
        dock.setWidget(full)
        self.window.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
        panel = SimpleNamespace(settings=settings if settings is not None else {}, full=full,
            content=full, pop_button=QtWidgets.QPushButton(),
            show_collapsed=lambda state: None, gui=lambda: None)
        host = module.PanelHost(dock, panel)
        app.processEvents()
        host._sketch.stop()
        return host

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        app.processEvents()

    def test_hidden_dock_stays_hidden_after_sketch(self):
        global editing
        host = self.host()
        host.dock.hide()
        editing = True
        host._watch_sketcher()
        editing = False
        host._watch_sketcher()
        self.assertTrue(host.dock.isHidden())

    def test_sketch_does_not_change_user_collapse_choice(self):
        global editing
        host = self.host()
        editing = True
        host._watch_sketcher()
        self.assertFalse(host.collapsed)
        host.collapse()
        editing = False
        host._watch_sketcher()
        self.assertTrue(host.collapsed)

    def test_hidden_preference_roundtrip(self):
        host = self.host()
        host.dock.hide()
        host.remember()
        self.assertIs(host.settings.get('visible'), False)
        restored = self.host(json.loads(json.dumps(host.settings)))
        self.assertTrue(restored.dock.isHidden())

    def test_left_dock_roundtrip(self):
        host = self.host()
        self.window.addDockWidget(QtCore.Qt.LeftDockWidgetArea, host.dock)
        host.remember()
        restored = self.host(json.loads(json.dumps(host.settings)))
        self.assertEqual(self.window.dockWidgetArea(restored.dock), QtCore.Qt.LeftDockWidgetArea)

    def test_native_workspace_is_untouched(self):
        host = self.host()
        before = (self.window.toolBarArea(self.native), self.native.pos(), self.native.isHidden())
        host.move_tasks_left()
        host._workbench_changed('SketcherWorkbench')
        self.assertEqual(self.window.dockWidgetArea(self.tasks), QtCore.Qt.RightDockWidgetArea)
        self.assertEqual(before, (self.window.toolBarArea(self.native), self.native.pos(), self.native.isHidden()))

    def test_explicit_reopen_works(self):
        host = self.host()
        host.collapse()
        host.dock.hide()
        host.bring_back()
        self.assertFalse(host.dock.isHidden())
        self.assertFalse(host.collapsed)

    def test_restart_with_hidden_collapsed_left_dock(self):
        host = self.host()
        self.window.addDockWidget(QtCore.Qt.LeftDockWidgetArea, host.dock)
        host.collapse()
        host.dock.hide()
        host.remember()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'panel.json'
            path.write_text(json.dumps(host.settings))
            result = subprocess.run([sys.executable, __file__, '--restore-settings', str(path)],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_floating_hidden_geometry_roundtrip(self):
        host = self.host({'floating': True, 'visible': False,
                          'float_geometry': [40, 40, 500, 400]})
        self.assertTrue(host.dock.isFloating())
        self.assertTrue(host.dock.isHidden())
        host.remember()
        restored = self.host(json.loads(json.dumps(host.settings)))
        self.assertEqual(restored.dock.geometry(), host.dock.geometry())
        self.assertTrue(restored.dock.isHidden())

    def test_workbench_does_not_reenable_hidden_toolbar(self):
        host = self.host()
        host.toolbar.hide()
        host._workbench_changed('SketcherWorkbench')
        self.assertTrue(host.toolbar.isHidden())

    def test_width_survives_collapse_and_restart(self):
        host = self.host({'docked_width': 480})
        app.processEvents()
        width = host.dock.width()
        host.collapse()
        host.remember()
        self.assertEqual(host.settings['docked_width'], width)
        restored = self.host(json.loads(json.dumps(host.settings)))
        self.assertEqual(restored.width_before, width)
        self.assertTrue(restored.collapsed)

    def test_pop_out_and_dock_back_preserve_the_chosen_side(self):
        host = self.host()
        self.window.addDockWidget(QtCore.Qt.LeftDockWidgetArea, host.dock)
        # No debounce wait: a quick pop-out must capture the current dock area.
        host.pop_out()
        host.dock_back()
        self.assertEqual(self.window.dockWidgetArea(host.dock), QtCore.Qt.LeftDockWidgetArea)

if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--restore-settings':
        case = WorkspaceTests()
        case.setUp()
        host = case.host(json.loads(Path(sys.argv[2]).read_text()))
        assert host.dock.isHidden()
        assert host.collapsed
        assert case.window.dockWidgetArea(host.dock) == QtCore.Qt.LeftDockWidgetArea
        case.tearDown()
    else:
        unittest.main(verbosity=2)
