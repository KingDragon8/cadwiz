from types import SimpleNamespace
import pytest
from CADWiz.integrations.cadwiz_plugin import slim_panel
from CADWiz.integrations.cadwiz_plugin.bridge import app_of


@pytest.mark.parametrize('name', ['Codex CLI', 'codex_cli', 'codex-cli'])
def test_cli_identity_is_not_desktop_codex(name):
    assert app_of(name) == 'codex_cli'


def test_codex_heartbeat_cannot_turn_selected_claude_green():
    bridge = SimpleNamespace(connected=True, connected_to=lambda app: app == 'codex_cli')
    status = slim_panel.connection(bridge, app='claude')
    assert status['light'] == slim_panel.RED
    assert 'Claude Desktop' in status['line']
    assert 'Codex in a terminal' in status['todo']


def test_auto_status_names_actual_connectors_without_claiming_model_access():
    bridge = SimpleNamespace(connected=True, connected_to=lambda app: app == 'codex_cli')
    status = slim_panel.connection(bridge)
    assert 'Codex in a terminal' in status['line'] and 'Claude' not in status['line']
    assert 'model access' in status['todo']


def test_legacy_aggregate_signal_does_not_name_an_assistant():
    status = slim_panel.connection(SimpleNamespace(connected=True))
    assert status['light'] != slim_panel.GREEN
    assert 'Claude' not in status['line']


def test_selected_claude_signal_is_distinct_from_verified_document_access():
    bridge = SimpleNamespace(connected=True, connected_to=lambda app: app == 'claude',
                             cad_ready_to=lambda app: False)
    status = slim_panel.connection(bridge, app='claude')
    assert status['light'] == slim_panel.GREEN
    assert 'connector detected' in status['line']
    assert 'model access' in status['todo']


def test_real_bridge_expiry_cannot_borrow_another_assistants_heartbeat(monkeypatch):
    from CADWiz.integrations.cadwiz_plugin import bridge as module, runtime_control
    monkeypatch.setattr(runtime_control, 'access_error', lambda: None)
    now = [1000.0]
    monkeypatch.setattr(module.time, 'time', lambda: now[0])
    bridge = module.Bridge.__new__(module.Bridge)
    bridge.hellos = {'claude': 1000.0}
    bridge.last_hello = 1000.0
    bridge.client = 'Claude Desktop'
    assert slim_panel.connection(bridge, app='claude')['light'] == slim_panel.GREEN
    now[0] += module.CONNECTED_WITHIN_S + 1
    bridge.client = 'Codex CLI'
    bridge.last_hello = now[0]
    bridge.hellos['codex_cli'] = now[0]
    status = slim_panel.connection(bridge, app='claude')
    assert status['light'] == slim_panel.RED and 'Codex in a terminal' in status['todo']
    assert slim_panel.connection(bridge, app='codex_cli')['light'] == slim_panel.GREEN


def test_recovery_guidance_does_not_promise_a_connection_or_assume_windows():
    guidance = slim_panel.connection(SimpleNamespace(connected=False))['todo']
    assert 'by the clock' not in guidance and 'within 30 seconds' not in guidance
    assert 'logs' in guidance
