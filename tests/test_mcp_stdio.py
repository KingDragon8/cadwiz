"""The connection itself: real messages in, real messages out, no other package."""
import io
import json
import os
import threading
import time

from CADWiz.integrations.cadwiz_plugin.mcp_stdio import MAX_MESSAGE_BYTES, Image, Server


def make():
    server = Server('T', version='9', instructions='hello')
    seen = {}

    @server.tool('Add', read_only=True)
    def add(a: float, b: float | None = None, names: list[str] | None = None, extra: dict | None = None, on: bool = False, n: int = 1) -> str:
        """Add things."""
        seen['add'] = (a, b, names, extra, on, n)
        return f'{a} é'

    @server.tool('Fail')
    def fail() -> str:
        raise RuntimeError('broken')

    @server.tool('Wait', waits=True)
    def wait(stopped: threading.Event) -> str:
        seen['cancelled'] = stopped.wait(5)
        return 'waited'

    return server, seen


def talk(server, *messages, pause=0.3):
    """Write the messages, wait for the answers, then close, as an AI app does."""
    read, write = os.pipe()
    out = io.BytesIO()
    thread = threading.Thread(target=server.run, args=(os.fdopen(read, 'rb'), out))
    thread.start()
    with os.fdopen(write, 'wb') as stream:
        for message in messages:
            if isinstance(message, float):
                time.sleep(message)
                continue
            stream.write(message if isinstance(message, bytes) else json.dumps(message).encode() + b'\n')
            stream.flush()
        time.sleep(pause)
    thread.join(5)
    assert not thread.is_alive()
    return [json.loads(line) for line in out.getvalue().splitlines()]


def ask(ident, method, **params):
    return {'jsonrpc': '2.0', 'id': ident, 'method': method, 'params': params}


def test_handshake_ping_list_and_unknown_method():
    server, _ = make()
    answers = talk(server, ask(0, 'initialize', protocolVersion='2025-06-18'), {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                   ask('p', 'ping'), ask(2, 'tools/list'), ask(3, 'resources/list'))
    assert answers[0]['result']['protocolVersion'] == '2025-06-18' and answers[0]['result']['instructions'] == 'hello'
    assert answers[1] == {'jsonrpc': '2.0', 'id': 'p', 'result': {}}
    tools = {tool['name']: tool for tool in answers[2]['result']['tools']}
    assert tools['add']['inputSchema']['required'] == ['a'] and tools['add']['annotations']['readOnlyHint'] is True
    assert tools['fail']['annotations']['readOnlyHint'] is False and 'stopped' not in tools['wait']['inputSchema']['properties']
    assert answers[3]['error']['code'] == -32601


def test_an_unknown_protocol_version_gets_one_we_speak():
    assert talk(make()[0], ask(1, 'initialize', protocolVersion='1999-01-01'))[0]['result']['protocolVersion'] == '2025-11-25'


def test_values_are_checked_and_harmless_variations_accepted():
    server, seen = make()
    assert not server.call('add', {'a': '3', 'names': '["x"]', 'extra': '{"k": 1}', 'n': 2.0})['isError']
    assert seen["add"] == (3.0, None, ["x"], {"k": 1}, False, 2)
    for bad in ({}, {'a': 'big'}, {'a': True}, {'a': 1, 'on': 'yes'}, {'a': 1, 'names': [1]}, {'a': 1, 'typo': 2}, [1]):
        assert server.call('add', bad)['isError'], bad


def test_a_failing_tool_is_an_answer_and_the_connection_lives():
    answers = talk(make()[0], ask(1, 'tools/call', name='fail'), ask(2, 'tools/call', name='nothing'), ask(3, 'tools/call', name='add', arguments={'a': 1}))
    by_id = {a['id']: a['result'] for a in answers}
    assert by_id[1]['isError'] and 'broken' in by_id[1]['content'][0]['text'] and by_id[2]['isError']
    assert by_id[3]['content'] == [{'type': 'text', 'text': '1.0 é'}]


def test_a_wait_does_not_hold_up_other_tools_and_can_be_cancelled():
    server, seen = make()
    answers = talk(server, ask(1, 'tools/call', name='wait'), ask(2, 'tools/call', name='add', arguments={'a': 1}), 0.2,
                   {'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 1}})
    assert [a['id'] for a in answers] == [2]          # a cancelled request gets no answer
    assert seen['cancelled'] is True


def test_closing_the_app_ends_the_wait():
    server, seen = make()
    talk(server, ask(1, 'tools/call', name='wait'), pause=0.1)
    time.sleep(0.2)
    assert seen['cancelled'] is True


def test_anything_that_is_not_the_protocol_closes_the_connection():
    good = ask(9, 'ping')
    for bad in (b'POST /call HTTP/1.1\r\n', b'{"id": 1}\n', b'[1]\n', b'\xff\xfe\n', b'[' * 200000 + b'\n'):
        assert talk(make()[0], bad, pause=0.05) == []
    assert MAX_MESSAGE_BYTES > 1_000_000 and talk(make()[0], b'\n', good)[0]['id'] == 9


def test_pictures_travel_as_pictures(tmp_path):
    (tmp_path / 'a.png').write_bytes(b'\x89PNG')
    assert Image(str(tmp_path / 'a.png')).content() == {'type': 'image', 'data': 'iVBORw==', 'mimeType': 'image/png'}
