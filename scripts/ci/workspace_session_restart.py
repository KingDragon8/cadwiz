"""QA-only real FreeCAD process restart and workspace preference persistence."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--app', type=Path, required=True)
parser.add_argument('--package', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
assert sys.platform == 'darwin' and os.environ.get('CI') == 'true'
out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
qa = Path(tempfile.mkdtemp(prefix='CADWiz workspace restart ', dir=os.environ['RUNNER_TEMP']))
profile = qa / 'profile'; profile.mkdir()
native = args.app / 'Contents/Resources/bin/python'
modules = [p for p in args.app.rglob('FreeCAD*.so')
           if p.name == 'FreeCAD.so' or p.name.startswith('FreeCAD.cpython-')]
assert len(modules) == 1
env = dict(os.environ, FREECAD_USER_HOME=str(profile), FREECAD_USER_DATA=str(profile),
           FREECAD_PY=str(native), FREECAD_APP=str(args.app),
           CADWIZ_SETTINGS_FILE=str(qa/'settings.json'), CADWIZ_SETUP_DIR=str(qa/'helper'),
           CADWIZ_PLUGIN_BRIDGE='on', CADWIZ_CLIENT_APP='auto',
           LOCALAPPDATA=str(qa/'plugin-data'), PYTHONPATH=str(modules[0].parent))


def run(command, label):
    result = subprocess.run(list(map(str, command)), env=env, capture_output=True,
                            text=True, errors='replace', timeout=180)
    (out/(label+'.log')).write_text(result.stdout+result.stderr)
    assert result.returncode == 0, label


run(['bash', args.package/'scripts/install_macos.sh'], 'install')
records = []
for phase in range(3):
    result_path = out/('phase-'+str(phase)+'.json')
    macro = qa/('phase-'+str(phase)+'.FCMacro')
    macro.write_text('''import json, os, traceback
from pathlib import Path
import FreeCADGui
from PySide import QtCore, QtWidgets

def finish():
    window = FreeCADGui.getMainWindow()
    result = {'phase': PHASE, 'pid': os.getpid()}
    try:
        # Do not activate CADWizWorkbench: that is an explicit reopen action.
        content = window.findChild(QtWidgets.QWidget, 'CADWiz_Slim_Panel')
        panel = getattr(content, '_cadwiz_panel', None)
        assert panel is not None, 'CADWiz did not start'
        host, dock = panel.host, panel.host.dock
        expected_path = Path(EXPECTED)
        expected = json.loads(expected_path.read_text()) if expected_path.exists() else {}
        if PHASE == 1:
            assert dock.isHidden(), 'Hidden panel reopened on FreeCAD restart'
            assert host.collapsed, 'Collapsed state was lost on FreeCAD restart'
            assert window.dockWidgetArea(dock) == QtCore.Qt.LeftDockWidgetArea, 'Dock side was lost'
            assert host.width_before == expected['docked_width'], 'Expanded width was lost'
            result['hidden_collapsed_left_and_width_restored'] = True
        if PHASE == 2:
            assert dock.isHidden() and dock.isFloating(), 'Floating hidden state was lost'
            rect = dock.geometry()
            actual = [rect.x(), rect.y(), rect.width(), rect.height()]
            assert actual == expected['float_geometry'], (actual, expected['float_geometry'])
            result['floating_hidden_geometry_restored'] = True
        if PHASE == 0:
            host.bring_back()
            window.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dock)
            host.collapse()
            dock.hide()
            host.remember()
            expected_path.write_text(json.dumps(host.settings))
        elif PHASE == 1:
            host.bring_back()
            host.pop_out()
            dock.setGeometry(80, 80, 600, 650)
            FreeCADGui.updateGui()
            dock.hide()
            host.remember()
            expected_path.write_text(json.dumps(host.settings))
        result['status'] = 'PASS'
    except Exception:
        result.update(status='FAIL', error=traceback.format_exc())
    finally:
        Path(RESULT).write_text(json.dumps(result, indent=2))
        window.close()
QtCore.QTimer.singleShot(12000, finish)
'''.replace('PHASE', str(phase)).replace('EXPECTED', repr(str(qa/'expected.json')))
       .replace('RESULT', repr(str(result_path))))
    run([args.app/'Contents/MacOS/FreeCAD', macro], 'gui-'+str(phase))
    record = json.loads(result_path.read_text())
    records.append(record)
    (out/'restart-result.json').write_text(json.dumps({'phases': records}, indent=2))
    assert record['status'] == 'PASS', record
assert len({r['pid'] for r in records}) == 3, 'Expected three actual FreeCAD processes'
(out/'restart-result.json').write_text(json.dumps({'status': 'PASS', 'phases': records,
    'scope': 'Application process restart, not an operating-system reboot'}, indent=2))
