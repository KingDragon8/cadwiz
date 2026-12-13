"""Infrastructure probe on a disposable GitHub Mac only; no product certification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import pwd
import shutil
import subprocess
import sys
import time

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--after-reboot', type=Path)
a = p.parse_args()
if a.after_reboot:
    qa = a.after_reboot.resolve()
    os.environ.update(json.loads((qa/'private-environment.json').read_text()))
assert sys.platform == 'darwin' and os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('CI') == 'true'


def boot():
    return subprocess.check_output(['/usr/sbin/sysctl', '-n', 'kern.boottime'], text=True).strip()


def upload(qa, before, name):
    env = dict(os.environ)
    # These names mirror @actions/core and the action.yml defaults. Hyphens
    # remain hyphens; a standalone invocation does not get runner defaults.
    env.update({'INPUT_NAME': name, 'INPUT_PATH': str(qa/'output'),
        'INPUT_RETENTION-DAYS': '7', 'INPUT_IF-NO-FILES-FOUND': 'error',
        'INPUT_COMPRESSION-LEVEL': '6', 'INPUT_OVERWRITE': 'false',
        'INPUT_INCLUDE-HIDDEN-FILES': 'false'})
    result = subprocess.run([before['node'], str(qa/'upload-action/dist/upload/index.js')],
                            env=env, capture_output=True, text=True, timeout=180)
    (qa/('private-upload-'+name+'.log')).write_text(result.stdout+result.stderr)
    if result.returncode:
        raise RuntimeError('Scoped artifact witness upload failed; no credentials are printed')


if a.after_reboot:
    before = json.loads((qa/'before.json').read_text())
    after = boot()
    if after == before['boot']:
        raise SystemExit(0)  # launchd's initial registration; wait for actual boot.
    out = qa/'output'
    record = {'status': 'PASS', 'scope': 'Hosted infrastructure only; no CADWiz release scenario certified',
              'os': platform.platform(), 'architecture': platform.machine(),
              'before_boot': before['boot'], 'after_boot': after,
              'sentinel_preserved': hashlib.sha256((qa/'sentinel').read_bytes()).hexdigest() == before['sentinel_sha256']}
    assert record['sentinel_preserved']
    (out/'after-reboot.json').write_text(json.dumps(record, indent=2))
    upload(qa, before, 'hosted-reboot-proof-'+platform.machine())
    raise SystemExit(0)

run_id = os.environ['GITHUB_RUN_ID']
assert run_id.isdigit()
qa = Path.home()/('cadwiz-reboot-probe-'+run_id)
qa.mkdir(exist_ok=False)
out = qa/'output'; out.mkdir()
required = ['ACTIONS_RUNTIME_TOKEN', 'ACTIONS_RESULTS_URL']
assert all(os.environ.get(k) for k in required), 'Scoped action artifact credentials required before reboot'
keys = required+['ACTIONS_RUNTIME_URL', 'GITHUB_RUN_ID', 'GITHUB_RUN_NUMBER', 'GITHUB_RUN_ATTEMPT',
    'GITHUB_REPOSITORY', 'GITHUB_WORKSPACE', 'GITHUB_JOB', 'GITHUB_ACTIONS', 'CI', 'RUNNER_TEMP', 'PATH',
    'HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY', 'http_proxy', 'https_proxy', 'no_proxy']
private = qa/'private-environment.json'
private.write_text(json.dumps({k: os.environ[k] for k in keys if k in os.environ}))
private.chmod(0o600)
upload_action = Path(os.environ['RUNNER_WORKSPACE']).parent/'_actions/actions/upload-artifact/v4'
assert (upload_action/'dist/upload/index.js').is_file()
shutil.copytree(upload_action, qa/'upload-action')
shutil.copy2(__file__, qa/'probe.py')
(qa/'sentinel').write_bytes(os.urandom(256))
before = {'boot': boot(), 'node': shutil.which('node'),
          'sentinel_sha256': hashlib.sha256((qa/'sentinel').read_bytes()).hexdigest()}
assert before['node']
(qa/'before.json').write_text(json.dumps(before))
(out/'before-reboot.json').write_text(json.dumps({'status': 'READY', 'before_boot': before['boot'],
    'scope': 'Intentional disposable hosted-Mac OS reboot; original worker disconnect is expected'}, indent=2))
upload(qa, before, 'hosted-reboot-upload-selftest')
# Prove the complete artifact-upload path before testing OS continuity.
callback_python = Path('/usr/bin/python3')
subprocess.run([str(callback_python), '-c', 'import json, plistlib, pwd'], check=True)
label = 'com.cadwiz.qa-reboot.'+run_id
plist = qa/'daemon.plist'
plist.write_bytes(plistlib.dumps({'Label': label, 'RunAtLoad': True,
    'UserName': pwd.getpwuid(os.getuid()).pw_name,
    'ProgramArguments': [str(callback_python), str(qa/'probe.py'), '--after-reboot', str(qa)],
    'WorkingDirectory': str(qa), 'StandardOutPath': str(qa/'private-daemon.log'),
    'StandardErrorPath': str(qa/'private-daemon.log')}))
installed = Path('/Library/LaunchDaemons')/(label+'.plist')
subprocess.run(['sudo', 'cp', str(plist), str(installed)], check=True)
subprocess.run(['sudo', 'chown', 'root:wheel', str(installed)], check=True)
subprocess.run(['sudo', 'chmod', '644', str(installed)], check=True)
subprocess.run(['sudo', 'launchctl', 'bootstrap', 'system', str(installed)], check=True)
print('Prepared isolated reboot witness; no owner machine or product files are involved.', flush=True)
subprocess.run(['sudo', '/sbin/shutdown', '-r', 'now'], check=True)
time.sleep(900)
