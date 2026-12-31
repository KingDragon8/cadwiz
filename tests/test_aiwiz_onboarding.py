import json
from types import SimpleNamespace
import pytest
from CADWiz.integrations.cadwiz_plugin.aiwiz import connected_apps, landing_tab, last_connected, desktop_route


@pytest.mark.parametrize('system', ['win32', 'darwin', 'linux'])
def test_new_and_returning_navigation_is_platform_independent(tmp_path, monkeypatch, system):
    import sys
    monkeypatch.setattr(sys, 'platform', system)
    path = tmp_path / 'onboarding.json'
    assert last_connected(path) == ''
    path.write_text(json.dumps({'schema': 1, 'connection_seen': True, 'app': 'chatgpt'}))
    assert last_connected(path) == 'chatgpt'
    assert landing_tab() == 0   # Not connected now: the page with the button, whatever happened before.
    assert connected_apps(None) == []  # Saved navigation never claims a live connection.


@pytest.mark.parametrize('raw', ['broken', '[]', '{}', '{"schema":1,"connection_seen":"yes"}',
                                 '{"schema":2,"connection_seen":true,"app":"claude"}', '{"schema":1,"connection_seen":true}',
                                 '{"schema":1,"connection_seen":true,"app":"other"}'])
def test_bad_or_unverified_navigation_record_returns_to_setup(tmp_path, raw):
    path = tmp_path / 'state.json'; path.write_text(raw)
    assert last_connected(path) == ''
    assert path.read_text() == raw


def test_live_connection_is_verified_per_assistant(tmp_path):
    bridge = SimpleNamespace(connected_to=lambda app: app == 'claude')
    assert connected_apps(bridge) == ['Claude Desktop']
    assert landing_tab(bridge) == 1
    assert connected_apps(SimpleNamespace(connected=True)) == []


def test_openai_app_lookup_targets_codex_identity(monkeypatch):
    from CADWiz.integrations.cadwiz_plugin import connect_claude
    monkeypatch.setattr(connect_claude.sys, 'platform', 'win32')
    calls = []
    def run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(stdout='running=False\nappid=OpenAI.Codex_example!App\n')
    monkeypatch.setattr(connect_claude.subprocess, 'run', run)
    result = connect_claude.ask_windows('chatgpt')
    assert result['appid'] == 'OpenAI.Codex_example!App'
    assert "OpenAI.Codex*!*" in calls[0][-1]
    assert "Name -eq 'ChatGPT'" not in calls[0][-1]
    assert connect_claude.APPS['chatgpt']['start'] == 'Codex'


def test_linux_offers_claude_desktop_beta_and_keeps_independent_cli_route():
    assert desktop_route('claude', 'linux')[2] is True
    assert desktop_route('chatgpt', 'linux') == ('Codex in a terminal', 'https://developers.openai.com/codex/cli/', True)
    for platform in ('win32', 'darwin'):
        assert desktop_route('claude', platform)[2] is True
        assert desktop_route('chatgpt', platform)[0] == 'Codex app'
