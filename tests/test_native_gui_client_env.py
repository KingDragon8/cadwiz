# SPDX-License-Identifier: LGPL-2.1-or-later
"""The external QA client must retain its interpreter rather than FreeCAD's."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('native_gui_check', ROOT / 'scripts/ci/native_design_handoff_gui.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_client_keeps_fixture_routing_without_embedded_python_environment():
    env = {'PYTHONHOME': '/embedded', 'PYTHONPATH': '/native-modules',
           'PYTHONUSERBASE': '/embedded-users', '__PYVENV_LAUNCHER__': '/native-python',
           'DYLD_LIBRARY_PATH': '/embedded-libs', 'DYLD_FRAMEWORK_PATH': '/frameworks',
           'CADWIZ_SETUP_DIR': '/fixture/helper', 'FREECAD_USER_HOME': '/fixture/profile',
           'PATH': '/external/bin'}
    assert module.client_environment(env) == {
        'CADWIZ_SETUP_DIR': '/fixture/helper', 'FREECAD_USER_HOME': '/fixture/profile', 'PATH': '/external/bin'}
    assert env['PYTHONHOME'] == '/embedded'


def test_external_client_can_import_mcp_with_poisoned_embedded_environment():
    env = dict(os.environ, PYTHONHOME='/does-not-exist', PYTHONPATH='/wrong-modules',
               __PYVENV_LAUNCHER__='/wrong-python', DYLD_LIBRARY_PATH='/wrong-libs')
    result = subprocess.run([sys.executable, '-I', '-c',
                             'import mcp,sys,json; print(json.dumps({"prefix":sys.prefix,"mcp":bool(mcp)}))'],
                            env=module.client_environment(env), text=True, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {'prefix': sys.prefix, 'mcp': True}
