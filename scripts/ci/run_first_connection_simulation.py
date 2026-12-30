# SPDX-License-Identifier: LGPL-2.1-or-later
"""Run first_connection_simulation.py in the real FreeCAD, in its light and dark themes.

    python scripts/ci/run_first_connection_simulation.py FREECAD_FOLDER OUTPUT [REPOSITORY]

Linux (an extracted AppImage, on a virtual screen) and Windows (the portable folder).
Every run uses a disposable home; the user's own settings are never touched.
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS = sys.platform == 'win32'


def play(freecad, out, repo, theme):
    folder = out / theme.replace(' ', '-')
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    home = Path(tempfile.mkdtemp(prefix='cadwiz-sim-'))
    (home / 'user/Mod').mkdir(parents=True)
    addon = home / 'user/Mod/CADWiz'
    if WINDOWS:
        subprocess.run(['cmd', '/c', 'mklink', '/J', str(addon), str(repo)], check=True, capture_output=True)
    else:
        addon.symlink_to(repo)
    shutil.copyfile(next(freecad.rglob(f'PreferencePacks/{theme}/{theme}.cfg')), home / 'user.cfg')
    env = dict(os.environ, CI='true', HOME=str(home), FREECAD_USER_HOME=str(home / 'user'), CODEX_HOME=str(home / 'codex'),
               CADWIZ_SETUP_DIR=str(home / 'setup'), CADWIZ_SIM_THEME=theme, CADWIZ_SIM_OUT=str(folder), LIBGL_ALWAYS_SOFTWARE='1')
    if WINDOWS:
        for name in ('APPDATA', 'LOCALAPPDATA', 'USERPROFILE'):
            (home / name).mkdir()
            env[name] = str(home / name)
        start = [str(next(p for p in (freecad / 'bin/freecad.exe', freecad / 'freecad.exe') if p.is_file()))]
    else:
        env.update(XDG_DATA_HOME=str(home / 'data'), XDG_CONFIG_HOME=str(home / 'config'))
        start = ['xvfb-run', '-a', '-s', f"-screen 0 {os.environ.get('CADWIZ_SIM_SCREEN', '1600x1000')}x24", str(freecad / 'AppRun')]
    with (folder / 'console.txt').open('wb') as console:
        try:
            subprocess.run([*start, '--user-cfg', str(home / 'user.cfg'), '--log-file', str(folder / 'freecad.log'),
                            str(HERE / 'first_connection_simulation.py')], env=env, stdout=console, stderr=console, timeout=700, check=False)
        except subprocess.TimeoutExpired:
            pass                # no report below says so
    try:
        report = json.loads((folder / 'report.json').read_text(encoding='utf-8'))
    except OSError:
        print(f'FAIL: {theme}, FreeCAD did not finish the simulation')
        for name, last in (('console.txt', 1500), ('progress.txt', 600), ('stuck.txt', 5000)):
            with contextlib.suppress(OSError):
                print(f'--- {name}\n' + (folder / name).read_text(encoding='utf-8', errors='replace')[-last:])
        return False
    everything = next((s['windows'] for s in report['scenes'] if s['scene'] == 'press everything'), ['press everything did not finish'])
    print('PASS' if report['passed'] else 'FAIL', f"{theme}: {len(report['scenes'])} scenes, {everything[0]}, {len(report['findings'])} problems", flush=True)
    for f in report['findings'][:60]:
        print('   -', f['scene'], '|', f['problem'], f.get('contrast', ''), '|', f['text'].replace('\n', ' ')[-300:])
    return report['passed']


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    freecad, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    repo = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else HERE.parents[1]
    only = os.environ.get('CADWIZ_SIM_ONLY')
    results = [play(freecad, out, repo, theme) for theme in ([only] if only else ['FreeCAD Light', 'FreeCAD Dark'])]
    raise SystemExit(0 if all(results) else 1)
