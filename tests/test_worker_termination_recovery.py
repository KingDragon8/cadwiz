"""Actual disposable OS processes: terminate, reap, preserve accepted bytes, run again."""
from pathlib import Path
from types import SimpleNamespace as NS
import sys,time,subprocess,json
import pytest
from CADWiz.integrations.ai_master import executor
from CADWiz.integrations.cadwiz_plugin.engineering_control import ControlError


def fixture(tmp_path,monkeypatch):
    worker=tmp_path/'worker.py'
    worker.write_text('''import sys,json,time,os
from pathlib import Path
r=json.loads(Path(sys.argv[1]).read_text())
root=Path(r['project_dir'])
if r['action']=='finish':
 Path(r['result_path']).write_text(json.dumps({'ok':True}))
else:
 (root/'staged').write_text(str(os.getpid()))
 while True:time.sleep(.05)
''')
    monkeypatch.setattr(executor,'WORKER',worker)
    accepted=tmp_path/'accepted.FCStd';accepted.write_bytes(b'unchanged accepted model')
    return tmp_path,accepted


def test_forced_timeout_reaps_process_and_next_job_succeeds(tmp_path,monkeypatch):
    folder,accepted=fixture(tmp_path,monkeypatch)
    clock=NS(monotonic=lambda:100 if (folder/'staged').exists() else 0,sleep=time.sleep)
    monkeypatch.setattr(executor,'time',clock)
    with pytest.raises(executor.WorkerTimedOut):
        executor.run_worker_job({'action':'wait','time_limit_s':1,'project_dir':str(folder)},project_dir=str(folder),freecadcmd=Path(sys.executable))
    assert accepted.read_bytes()==b'unchanged accepted model'
    monkeypatch.setattr(executor,'time',time)
    assert executor.run_worker_job({'action':'finish','project_dir':str(folder)},project_dir=str(folder),freecadcmd=Path(sys.executable))['ok']


def test_explicit_cancel_preserves_control_error_and_next_job_succeeds(tmp_path,monkeypatch):
    folder,accepted=fixture(tmp_path,monkeypatch)
    def cancel():
        if (folder/'staged').exists():raise ControlError('CANCELLED','Owner cancelled')
    with pytest.raises(ControlError,match='Owner cancelled'):
        executor.run_worker_job({'action':'wait','project_dir':str(folder)},project_dir=str(folder),pump=cancel,freecadcmd=Path(sys.executable))
    assert accepted.read_bytes()==b'unchanged accepted model'
    assert executor.run_worker_job({'action':'finish','project_dir':str(folder)},project_dir=str(folder),freecadcmd=Path(sys.executable))['ok']
