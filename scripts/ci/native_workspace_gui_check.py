"""Real Sketcher transitions in the disposable CI FreeCAD GUI only."""
import os


def check(app, gui, panel):
    assert os.environ.get('CI') == 'true', 'Disposable CI desktop only'
    host = panel.host
    pid = os.getpid()
    previous = app.ActiveDocument.Name if app.ActiveDocument else None
    workbench = gui.activeWorkbench().name()
    hidden, collapsed = host.dock.isHidden(), host.collapsed
    dock_area = gui.getMainWindow().dockWidgetArea(host.dock)
    doc = app.newDocument('CADWizWorkspaceRegression')
    name = doc.Name
    sketch = doc.addObject('Sketcher::SketchObject', 'WorkspaceSketch')
    doc.recompute()

    def settle():
        # Run actual Qt callbacks, including the former 500 ms sketch watcher.
        loop = panel.QtCore.QEventLoop()
        panel.QtCore.QTimer.singleShot(750, loop.quit)
        run = getattr(loop, 'exec', None) or loop.exec_
        run()
        gui.updateGui()

    try:
        host.dock.hide()
        gui.activateWorkbench('SketcherWorkbench')
        settle()
        assert host.dock.isHidden(), 'Workbench activation reopened the hidden panel'
        assert gui.getDocument(name).setEdit(sketch.Name), 'Sketch edit did not start'
        settle()
        assert host.dock.isHidden(), 'Sketch entry reopened the hidden panel'
        gui.getDocument(name).resetEdit()
        settle()
        assert host.dock.isHidden(), 'Sketch exit reopened the hidden panel'

        host.bring_back()
        host.collapse()
        assert gui.getDocument(name).setEdit(sketch.Name)
        settle()
        gui.getDocument(name).resetEdit()
        settle()
        assert host.collapsed, 'Sketch exit expanded the explicitly collapsed panel'
        host.bring_back()
        settle()
        assert not host.dock.isHidden() and not host.collapsed, 'Explicit reopen failed'
        window = gui.getMainWindow()
        window.addDockWidget(panel.QtCore.Qt.LeftDockWidgetArea, host.dock)
        host.pop_out()
        host.dock_back()
        settle()
        assert window.dockWidgetArea(host.dock) == panel.QtCore.Qt.LeftDockWidgetArea, 'Dock back lost the chosen side'
        assert os.getpid() == pid, 'GUI process changed'
        return {'status': 'PASS', 'real_sketch_entry_exit': True,
                'hidden_preserved': True, 'collapsed_preserved': True,
                'explicit_reopen': True, 'dock_back_preserves_side': True, 'gui_pid': pid}
    finally:
        gui.getDocument(name).resetEdit()
        app.closeDocument(name)
        gui.activateWorkbench(workbench)
        gui.getMainWindow().addDockWidget(dock_area, host.dock)
        if previous and app.getDocument(previous):
            app.setActiveDocument(previous)
        if collapsed:
            host.collapse()
        else:
            host.expand()
        host.dock.setVisible(not hidden)
