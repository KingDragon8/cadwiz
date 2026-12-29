import importlib
import pytest
from CADWiz.integrations.cadwiz_plugin import runtime_control as control


@pytest.fixture
def area(tmp_path,monkeypatch):
    path=tmp_path/'runtime-control.json'
    monkeypatch.setattr(control,'state_path',lambda:path)
    return path


def test_disconnect_does_not_touch_mcp_configuration_or_disable_local_functions(area,tmp_path):
    config=tmp_path/'config.toml';config.write_text('unrelated and externally modified settings')
    control.set_state(assistant_access=False)
    assert control.load()=={'enabled':True,'assistant_access':False}
    assert control.access_error()['error_code']=='CW-DISCONNECTED'
    assert config.read_text()=='unrelated and externally modified settings'
    assert 'assistant_access' in area.read_text()


def test_disable_persists_and_enable_does_not_silently_reconnect(area):
    control.set_state(enabled=False)
    assert control.load()=={'enabled':False,'assistant_access':False}
    assert control.access_error()['error_code']=='CW-DISABLED'
    control.set_state(enabled=True)
    assert control.access_error()['error_code']=='CW-DISCONNECTED'
    control.set_state(assistant_access=True)
    assert control.access_error() is None


def test_corrupt_control_is_fail_closed_and_preserved(area):
    area.write_text('not json')
    assert control.access_error()['error_code']=='CW-DISABLED'
    with pytest.raises(ValueError):control.set_state(enabled=True)
    assert area.read_text()=='not json'


def test_bridge_refuses_tools_after_disconnect(area):
    from CADWiz.integrations.cadwiz_plugin.bridge import Bridge
    calls=[];bridge=Bridge(lambda *args:calls.append(args) or {'ok':True},info_path=area.parent/'bridge.json')
    try:
        control.set_state(assistant_access=False)
        result=bridge.submit('build_model',{})
        assert result['error_code']=='CW-DISCONNECTED'
        assert not calls
    finally:
        bridge.stop()


def test_queued_work_is_rejected_on_disconnect_and_not_replayed_after_enable(area):
    import threading
    from CADWiz.integrations.cadwiz_plugin.bridge import Bridge
    calls=[];bridge=Bridge(lambda *args:calls.append(args) or {'ok':True},run_on_gui=lambda fn:None,info_path=area.parent/'bridge.json')
    box={};done=threading.Event()
    bridge._jobs.put(('build_model',{},box,done))
    try:
        control.set_state(assistant_access=False)
        bridge.cancel_operations()
        assert done.is_set() and box['reply']['verification_status']=='CANCELLED'
        control.set_state(assistant_access=True)
        bridge.drain()
        assert calls==[]
    finally:bridge.stop()


def test_cancelled_connector_does_not_launch_an_assistant_after_discovery(area,monkeypatch):
    import threading
    from CADWiz.integrations.cadwiz_plugin.connect_claude import Connector
    from CADWiz.integrations.cadwiz_plugin import connection_control
    entered=threading.Event();release=threading.Event();opened=[]
    monkeypatch.setattr(connection_control,'reconnect',lambda _:False)
    def discover(_):
        entered.set();assert release.wait(5)
        return {'running':False,'appid':'assistant'}
    connector=Connector(ask=discover,opener=opened.append)
    assert entered.wait(5)
    connector.cancel();release.set();connector.thread.join(5)
    assert not connector.thread.is_alive() and connector.stage=='cancelled' and opened==[]


def test_real_bridge_heartbeat_is_denied_and_listener_is_closed_on_stop(area):
    import json,socket,urllib.request,urllib.error
    from CADWiz.integrations.cadwiz_plugin.bridge import Bridge
    bridge=Bridge(lambda *_:{'ok':True},info_path=area.parent/'bridge.json').start()
    port=bridge.port
    try:
        control.set_state(assistant_access=False)
        request=urllib.request.Request(f'http://127.0.0.1:{port}/hello',data=b'{}',headers={'X-CADWiz-Token':bridge.token})
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=3)
        assert error.value.code==403 and json.loads(error.value.read())['error_code']=='CW-DISCONNECTED'
        assert bridge.last_hello==0 and bridge.connected is False
    finally:bridge.stop()
    assert not bridge._thread.is_alive()
    with socket.socket() as probe:
        probe.settimeout(1)
        assert probe.connect_ex(('127.0.0.1',port))!=0
