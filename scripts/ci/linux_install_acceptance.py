# SPDX-License-Identifier: LGPL-2.1-or-later
"""Install on Linux the way the website says, and open the result in the real FreeCAD.

    python scripts/ci/linux_install_acceptance.py FREECAD.AppImage CADWIZ.zip OUTPUT

A clean, disposable home: the AppImage and the customer's ZIP lie in Downloads, and the only
command is `bash scripts/install.sh`. Then FreeCAD starts, CADWiz must be in its list and open its
panel, and the command Codex would run must answer. All of it again over the first installation.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

INSIDE = '''
import json, os, sys, traceback
import FreeCADGui
from PySide import QtCore, QtWidgets
out = os.environ['CADWIZ_LINUX_OUT']
def check():
    result = {'listed': 'CADWizWorkbench' in FreeCADGui.listWorkbenches()}
    try:
        FreeCADGui.activateWorkbench('CADWizWorkbench')
        from freecad.CADWiz import integrations
        from freecad.CADWiz.integrations.cadwiz_plugin import CADWIZ_VERSION, addon, install_setup
        result.update(version=CADWIZ_VERSION, place=integrations.__path__[0])
        dock = addon.show_panel()
        def finish():
            result['panel'] = dock.isVisible()
            result['connection'] = install_setup.server_values(install_setup.runtime())
            FreeCADGui.getMainWindow().grab().save(out + '.png')
            open(out + '.json', 'w').write(json.dumps(result))
            os._exit(0)
        QtCore.QTimer.singleShot(8000, finish)
    except Exception:
        result['error'] = traceback.format_exc()
        open(out + '.json', 'w').write(json.dumps(result))
        os._exit(1)
QtCore.QTimer.singleShot(3000, check)
'''


def main():
    image, archive, out = (Path(a).resolve() for a in sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix='cadwiz linux '))
    downloads = home / 'Downloads'
    downloads.mkdir()
    freecad = downloads / image.name
    shutil.copyfile(image, freecad)
    freecad.chmod(0o755)
    with zipfile.ZipFile(archive) as package:
        package.extractall(downloads)
    folder = next(p for p in downloads.iterdir() if p.is_dir())
    version = folder.name.rsplit('-', 1)[1]
    inside = home / 'inside.py'
    inside.write_text(INSIDE)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('XDG_', 'CADWIZ_', 'FREECAD_', 'PYTHON'))}
    env.update(HOME=str(home), LIBGL_ALWAYS_SOFTWARE='1')
    for turn in ('clean install', 'installed again'):
        done = subprocess.run(['bash', 'scripts/install.sh'], cwd=folder, env=env, capture_output=True, text=True, timeout=300)
        print(f'--- {turn}\n{done.stdout}{done.stderr}')
        assert done.returncode == 0, turn
        name = out / turn.replace(' ', '-')
        subprocess.run(['xvfb-run', '-a', '-s', '-screen 0 1600x1000x24', str(freecad), str(inside)],
                       env=dict(env, CADWIZ_LINUX_OUT=str(name)), timeout=300, check=False)
        seen = json.loads(Path(str(name) + '.json').read_text())
        print(json.dumps(seen, indent=2))
        assert seen['listed'] and seen.get('panel') and seen['version'] == version, seen
        assert seen['place'].startswith(str(home)), 'not the installed copy'
        connection = seen['connection']
        assert connection['command'] == str(freecad), 'the command must still exist after FreeCAD closes'
        answer = subprocess.run([connection['command'], *connection['args'], '--check'], env=env, capture_output=True, text=True, timeout=120)
        assert answer.returncode == 0 and json.loads(answer.stdout)['ok'], answer.stderr
        print('Codex\'s command answers:', answer.stdout.strip())
    print(f'PASS: CADWiz {version} installs, opens and answers on Linux')


if __name__ == '__main__':
    main()
