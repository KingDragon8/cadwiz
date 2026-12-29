"""The AI connection: off until the user turns it on, remembered, and closed to web pages."""
import http.client
import json
import os
import socket
import threading
from types import SimpleNamespace

import pytest

from CADWiz.integrations.cadwiz_plugin import addon, connection_control, runtime_control, slim_panel
from CADWiz.integrations.cadwiz_plugin.bridge import Bridge


@pytest.fixture
def area(tmp_path, monkeypatch):
    monkeypatch.setenv('CADWIZ_PLUGIN_DIR', str(tmp_path))
    monkeypatch.setattr(runtime_control, 'state_path', lambda: tmp_path / 'runtime-control.json')
    monkeypatch.setattr(runtime_control, 'DEFAULT', {'enabled': True, 'assistant_access': False})
    monkeypatch.setattr(connection_control, 'directory', lambda: tmp_path / 'connectors')
    return tmp_path


def test_the_shipped_default_is_off():
    import ast
    import inspect
    import pathlib

    tree = ast.parse(pathlib.Path(inspect.getsourcefile(runtime_control)).read_text(encoding='utf-8'))
    value = next(n.value for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == 'DEFAULT')
    assert ast.literal_eval(value) == {'enabled': True, 'assistant_access': False}


def test_nothing_listens_until_the_user_turns_it_on_and_the_choice_is_remembered(area, monkeypatch):
    said = []
    monkeypatch.setattr(addon, 'import_module', lambda name: SimpleNamespace(Console=SimpleNamespace(PrintWarning=said.append)))
    bridge = Bridge(lambda *_: {'ok': True}, info_path=area / 'bridges' / '1.json')
    monkeypatch.setattr(addon, '_bridge', bridge)
    addon.start_ai_connection()
    assert not bridge.listening and bridge.port == 0 and not bridge.info_path.exists() and not said
    assert slim_panel.connection(bridge)['line'] == slim_panel.AI_OFF
    from CADWiz.integrations.cadwiz_plugin.panel_pages import ai_lights
    for choice in ('auto', 'claude', 'chatgpt', 'codex_cli'):
        assert [light['line'] for light in ai_lights(bridge, choice)] == [slim_panel.AI_OFF]
    runtime_control.set_state(assistant_access=True)
    addon.start_ai_connection()
    addon.start_ai_connection()                       # again changes nothing and is not said twice
    try:
        assert bridge.listening and len(said) == 1 and 'run code on this computer' in said[0]
        assert os.name == 'nt' or bridge.info_path.stat().st_mode & 0o077 == 0
        assert runtime_control.load()['assistant_access'] is True      # what the next FreeCAD start reads
        port, first = bridge.port, bridge.token
        bridge.close()
        assert not bridge.info_path.exists()
        with socket.socket() as probe:
            probe.settimeout(1)
            assert probe.connect_ex(('127.0.0.1', port)) != 0
        bridge.start()
        assert bridge.token != first                  # an old token never works again
    finally:
        bridge.stop()


def _ask(port, headers, method='POST', body=b'{}', path='/hello'):
    link = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    link.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
    for name, value in headers:
        link.putheader(name, value)
    link.putheader('Content-Length', str(len(body)))
    link.endheaders(body)
    answer = link.getresponse()
    answer.read()
    return answer.status


def _refusals(port, token, path):
    here, key = ('Host', f'127.0.0.1:{port}'), ('X-CADWiz-Token', token)
    assert _ask(port, [here, key], path=path) == 200
    for headers in ([here, key, ('Origin', 'https://example.com')], [here, key, ('Origin', 'null')], [here, key, ('Origin', '')],
                    [here, key, ('Origin', f'http://127.0.0.1:{port}')], [('Host', f'evil.example:{port}'), key],
                    [('Host', f'localhost:{port}'), key], [('Host', '127.0.0.1'), key], [key], [here, ('Host', 'evil.example'), key],
                    [here], [here, ('X-CADWiz-Token', '')], [here, ('X-CADWiz-Token', token + 'x')]):
        assert _ask(port, headers, path=path) == 403, headers
    for method in ('GET', 'OPTIONS', 'PUT'):
        assert _ask(port, [here, key], method=method, path=path) == 501
    assert _ask(port, [here, key], path='/other') == 404


def test_web_pages_are_refused_even_with_the_token(area):
    runtime_control.set_state(assistant_access=True)
    calls = []
    bridge = Bridge(lambda *a: calls.append(a) or {'ok': True}, info_path=area / 'b.json').start()
    try:
        _refusals(bridge.port, bridge.token, '/hello')
        good = [('Host', f'127.0.0.1:{bridge.port}'), ('X-CADWiz-Token', bridge.token)]
        for bad in (b'nope', b'[1]', b'\xff', b'{"tool": "measure", "arguments": [1]}'):
            assert _ask(bridge.port, good, body=bad, path='/call') == 400
        assert not calls
    finally:
        bridge.stop()


def test_the_connectors_own_check_in_door_has_the_same_lock(area):
    server = connection_control.start('claude', lambda: True)
    try:
        path = next((area / 'connectors').glob('*.json'))
        info = json.loads(path.read_text())
        assert os.name == 'nt' or path.stat().st_mode & 0o077 == 0
        _refusals(info['port'], info['token'], '/reconnect')
        assert connection_control.set_up_before('claude') and connection_control.set_up_before('auto')
        assert not connection_control.set_up_before('chatgpt')
        path.write_text(json.dumps({**info, 'version': '1.0.0'}))      # last release's extension still needs its update
        assert not connection_control.set_up_before('claude')
    finally:
        server.shutdown()
        server.server_close()


def test_the_advice_never_suggests_always_allowing_code():
    from CADWiz.integrations.cadwiz_plugin.panel_pages import APPROVAL_ADVICE
    from CADWiz.integrations.cadwiz_plugin.server import build_server

    titles = {tool.title: tool for tool in build_server().tools.values()}
    safe, _, rest = APPROVAL_ADVICE.partition('Leave the others on Ask')
    assert 'Build with code' not in safe and 'Edit a shape with code' not in safe
    assert 'without showing you first' in rest and 'Build with code' in rest
    looking = safe.split('Looking: ')[1].split('\n')[0].split(', ')
    for words in looking:
        match = [t for title, t in titles.items() if title.startswith(words)]
        assert match and all(t.annotations['readOnlyHint'] for t in match), words
    assert 'Change sizes' in titles


def test_the_panels_own_work_never_depends_on_the_ai_connection(area):
    """Found on the Mac check, 2026-12-29: with the connection off, drawings, print
    checks and dimension edits started from the panel were cancelled."""
    from CADWiz.integrations.cadwiz_plugin.engineering_control import ControlError

    ran = []

    def work(tool, arguments):
        bridge.stop_if_cancelled()
        if arguments.get('turn_off'):
            runtime_control.set_state(assistant_access=False)
            bridge.stop_if_cancelled()
        ran.append(tool)
        return {'ok': True}

    bridge = Bridge(work, run_on_gui=lambda fn: None, info_path=area / 'b.json')
    assert work('drawing', {})['ok']                                 # never turned on
    runtime_control.set_state(assistant_access=True)
    bridge.start()
    runtime_control.set_state(assistant_access=False)
    bridge.close()
    assert work('drawing', {})['ok']                                 # turned off again
    runtime_control.set_state(assistant_access=True)
    box, done = {}, threading.Event()
    bridge._jobs.put(('build_model', {'turn_off': True}, box, done))
    with pytest.raises(ControlError):                                # the AI's own work does stop
        bridge.drain()
    assert ran == ['drawing', 'drawing'] and not bridge.active_tool
