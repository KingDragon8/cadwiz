# SPDX-License-Identifier: LGPL-2.1-or-later
"""Actual Qt buttons -> packaged MCP wait -> protected native geometry change.

Only disposable profiles and fixture documents are permitted. The client is
identified as a protocol test client, never an actual AI assistant session.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def client_environment(environ):
    """Keep fixture routing but do not inherit FreeCAD's Python/loader identity."""
    excluded = {'PYTHONHOME', 'PYTHONPATH', 'PYTHONUSERBASE', '__PYVENV_LAUNCHER__'}
    return {key: value for key, value in environ.items()
            if key not in excluded and not key.startswith('DYLD_')}


def check(app, gui, folder, panel):
    folder = Path(folder).resolve()
    profile = Path(os.environ['FREECAD_USER_HOME']).resolve()
    assert Path(app.getUserAppDataDir()).resolve().is_relative_to(profile), 'Disposable FreeCAD profile required'
    assert str(profile) != str(Path.home()), 'Never use the owner profile'
    folder.mkdir(parents=True, exist_ok=True)
    from native_fixtures import plate
    root = Path(__file__).resolve().parents[2]
    doc = plate('ButtonHandoffFixture')
    document_name = doc.Name  # Worker acceptance reloads the native Document object.
    doc.saveAs(str(folder / 'ButtonHandoffFixture.FCStd'))
    app.setActiveDocument(doc.Name)
    session = panel.session()
    from freecad.CADWiz.integrations.cadwiz_plugin.document_actions import user_document_operation
    # Explicit disposable-fixture choice through the same boundary as Working file.
    assert user_document_operation(session, {'mode': 'modify', 'document': doc.Name})['ok']
    for obj in doc.Body.Group:
        obj.ViewObject.Visibility = obj == doc.Body.Tip
    gui.activeDocument().activeView().viewAxonometric()
    gui.activeDocument().activeView().fitAll()
    # The same steps as the panel's Turn on AI connection button, without opening an assistant.
    from freecad.CADWiz.integrations.cadwiz_plugin.runtime_control import set_state
    from freecad.CADWiz.integrations.cadwiz_plugin.addon import start_ai_connection
    set_state(assistant_access=True)
    start_ai_connection()
    panel.bridge().select_current()
    before_pid = os.getpid()
    before_width = doc.Body.Shape.BoundBox.XLength
    model_hash = hashlib.sha256(Path(doc.FileName).read_bytes()).hexdigest()
    native = os.environ['CADWIZ_TEST_FREECAD_PYTHON']
    setup = Path(os.environ['CADWIZ_SETUP_DIR'])
    setup.mkdir(parents=True, exist_ok=True)
    from freecad.CADWiz.integrations.cadwiz_plugin.install_setup import VERSION
    (setup / 'runtime.json').write_text(json.dumps({'version': VERSION, 'python': native, 'addon': str(root / 'freecad/CADWiz')}))
    client_python = os.environ['CADWIZ_HANDOFF_CLIENT_PYTHON']
    log = (folder / 'protocol-client.log').open('w', encoding='utf-8')
    child = subprocess.Popen([client_python, '-I', str(root / 'scripts/ci/native_design_handoff_client.py'),
                              '--root', str(root), '--output', str(folder), '--python', native, '--document', document_name],
                             stdout=log, stderr=subprocess.STDOUT, env=client_environment(os.environ))
    selected = False
    requested = False
    deadline = time.monotonic() + 200
    try:
        while child.poll() is None and time.monotonic() < deadline:
            gui.updateGui()
            state_file = folder / 'client-phase.json'
            try:
                phase = json.loads(state_file.read_text())['phase'] if state_file.exists() else ''
            except ValueError:
                phase = ''
            view = panel.concepts_view
            if phase == 'waiting_selection' and not selected:
                panel.show_screen(1)
                view.render()
                frames = [view.cards.itemAt(i).widget() for i in range(view.cards.count()) if view.cards.itemAt(i).widget()]
                if len(frames) == 2:
                    frames[1].findChild(panel.QtWidgets.QPushButton, 'CADWiz_Concept_Pick').click()
                    selected = True
            elif phase == 'waiting_build' and not requested:
                # Selection alone must leave the accepted model completely unchanged.
                assert doc.Body.Shape.BoundBox.XLength == before_width
                assert hashlib.sha256(Path(doc.FileName).read_bytes()).hexdigest() == model_hash
                assert view.make_3d.isEnabled()
                view.make_3d.click()
                requested = True
            time.sleep(.03)
        assert child.poll() is not None, 'Native GUI handoff deadline exceeded'
        assert child.returncode == 0, (child.returncode, (folder / 'protocol-client.log').read_text()[-6000:])
        result = json.loads((folder / 'client-result.json').read_text())
        assert child.returncode == 0 and result['status'] == 'PASS', result
        actual = app.getDocument(document_name)
        assert abs(actual.Body.Shape.BoundBox.XLength - 45) < .001
        assert actual.Body.Shape.isValid() and os.getpid() == before_pid
        result.update(actual_qt_button_selection=selected, actual_qt_build_button=requested,
                      measured_width_before=before_width, measured_width_after=actual.Body.Shape.BoundBox.XLength,
                      same_gui_pid=before_pid, source_model_unchanged_until_build_button=True)
        (folder / 'native-button-handoff.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        return result
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
        log.close()
