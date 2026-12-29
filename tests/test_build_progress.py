"""Activity follows real tool lifecycle; a queued request is not a running job."""
from types import SimpleNamespace
import threading

from CADWiz.integrations.cadwiz_plugin.build_progress import ProgressState
from CADWiz.integrations.cadwiz_plugin.bridge import Bridge
from CADWiz.integrations.cadwiz_plugin.build_progress import TimingHistory, timing_key


def test_waiting_does_not_claim_work_and_explains_long_wait():
    state = ProgressState(); state.request('project-a', 10)
    assert state.sample(None, 'project-a', 12) == ('Waiting for your assistant to start the 3D build', 2, True)
    assert 'return to its chat' in state.sample(None, 'project-a', 60)[0]
    assert state.sample(None, 'project-b', 61) is None


def test_readonly_calls_do_not_claim_a_build():
    assert ProgressState().sample(SimpleNamespace(active_tool='inspect_document'), 'a', 20) is None


def test_actual_work_then_completion_then_idle():
    state = ProgressState(); state.request('a', 10)
    bridge = SimpleNamespace(active_tool='build_model', active_started=20)
    assert state.sample(bridge, 'a', 23) == ('Working in FreeCAD', 3, True)
    bridge.active_tool = ''
    bridge.last_operation = {'id': 1, 'tool': 'build_model', 'ok': True, 'finished': 24}
    assert state.sample(bridge, 'a', 24)[2] is False
    assert state.sample(bridge, 'a', 35) is None


def test_failure_is_visible_not_an_endless_spinner():
    bridge = SimpleNamespace(last_operation={'id': 1, 'tool': 'build_model', 'ok': False, 'finished': 20})
    state = ProgressState()
    assert 'could not complete' in state.sample(bridge, 'a', 21)[0]
    assert state.sample(bridge, 'a', 32) is None


def test_old_result_cannot_acknowledge_a_new_request():
    state = ProgressState(); state.request('a', 20, previous_id=5)
    bridge = SimpleNamespace(last_operation={'id': 5, 'tool': 'build_model', 'ok': True, 'finished': 19})
    assert state.sample(bridge, 'a', 21)[0].startswith('Waiting')


def test_bridge_publishes_lifecycle_during_operation_and_clears_after_failure():
    bridge = None
    def call(tool, args):
        assert bridge.active_tool == tool and bridge.active_started > 0 and bridge.busy
        return {'ok': False}
    bridge = Bridge(call, run_on_gui=lambda fn: None)
    box, done = {}, threading.Event()
    bridge._jobs.put(('build_model', {}, box, done))
    bridge.drain()
    assert done.is_set() and not bridge.busy and bridge.active_tool == ''
    assert bridge.last_operation['tool'] == 'build_model' and bridge.last_operation['ok'] is False
    completed = dict(bridge.last_operation)
    bridge._jobs.put(('inspect_document', {}, {}, threading.Event()))
    bridge.drain()
    assert bridge.last_operation == completed  # A follow-up read cannot erase the build outcome.


def test_timings_need_enough_comparable_successful_samples(tmp_path):
    history = TimingHistory(tmp_path / 'timings.json')
    key = timing_key('build_model', {'code': 'example'})
    assert history.estimate(key) is None
    for n, seconds in enumerate([10, 11, 12, 10]):
        history.record(key, seconds, f'{n:064x}')
    assert history.estimate(key) is None
    history.record(key, 13, f'{4:064x}')
    assert history.estimate(key) == (7, 20)
    assert history.estimate(timing_key('build_model', {'code': 'different'})) is None
    assert 'example' not in history.path.read_text()


def test_panel_reload_does_not_count_one_operation_twice(tmp_path):
    path = tmp_path / 'timings.json'; key = 'a' * 64; run = 'b' * 64
    history = TimingHistory(path); history.record(key, 12, run)
    reloaded = TimingHistory(path); reloaded.record(key, 12, run)
    assert reloaded.samples[key] == [12]


def test_unpredictable_timings_do_not_produce_an_estimate(tmp_path):
    history = TimingHistory(tmp_path / 'timings.json'); key = 'a' * 64
    for n, seconds in enumerate([1, 2, 20, 100, 3]): history.record(key, seconds, f'{n:064x}')
    assert history.estimate(key) is None


def test_invalid_timings_do_not_pollute_history(tmp_path):
    history = TimingHistory(tmp_path / 'timings.json'); key = 'a' * 64
    for value in [float('nan'), float('inf'), -1, True, None]: history.record(key, value, 'b' * 64)
    assert not history.samples and not history.path.exists()


def test_corrupt_history_is_preserved_and_does_not_block_progress(tmp_path):
    path = tmp_path / 'timings.json'; path.write_bytes(b'{broken')
    history = TimingHistory(path); history.record('a' * 64, 12, 'b' * 64)
    assert path.read_bytes() == b'{broken' and history.estimate('a' * 64) is None
