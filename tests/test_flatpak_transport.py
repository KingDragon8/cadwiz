# SPDX-License-Identifier: LGPL-2.1-or-later
"""Host/sandbox routing fixtures; native sandbox acceptance is a separate workflow."""
import json
import sys
import tomllib
from pathlib import Path

import pytest
from integrations.cadwiz_plugin import flatpak_transport as fp, install_setup as setup, server
from integrations.cadwiz_plugin.bridge import Bridge
from integrations.cadwiz_plugin.session import plugin_data_dir

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux sandbox route")


@pytest.fixture
def private(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.delenv("FLATPAK_ID", raising=False)
    monkeypatch.delenv("CADWIZ_FLATPAK", raising=False)
    monkeypatch.delenv("CADWIZ_FLATPAK_INSTALLATION", raising=False)
    monkeypatch.delenv("CADWIZ_FREECAD_PID", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path/"native"))
    monkeypatch.setenv("CADWIZ_SETUP_DIR", str(tmp_path/"setup"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path/"codex"))
    server._chosen.clear()
    yield tmp_path
    server._chosen.clear()


def test_private_state_same_inside_and_outside_sandbox(private, monkeypatch):
    native = plugin_data_dir()
    monkeypatch.setenv("FLATPAK_ID", fp.APP_ID)
    monkeypatch.setenv("XDG_DATA_HOME", str(private/".var/app"/fp.APP_ID/"data"))
    sandbox = plugin_data_dir()
    assert native != sandbox
    monkeypatch.delenv("FLATPAK_ID")
    monkeypatch.setenv("CADWIZ_FLATPAK", "1")
    assert plugin_data_dir() == sandbox


def test_offer_only_accepts_addon_in_private_mod_folder(private, monkeypatch):
    monkeypatch.setenv("FLATPAK_ID", fp.APP_ID)
    monkeypatch.setenv("XDG_DATA_HOME", str(private/".var/app"/fp.APP_ID/"data"))
    profile = fp.app_data()/"FreeCAD/v1-1"
    info = {"route":"flatpak","profile":str(profile),"addon":str(profile/"Mod/CADWiz"),"installation":"/app"}
    fp.offer(info, "1.1.4")
    offer = next((fp.state_dir()/"offers").glob("*.json"))
    assert json.loads(offer.read_text())["installation_id"] == setup.runtime_identity(info)
    with pytest.raises(ValueError, match="Mod|profile"):
        fp.offer(dict(info, addon=str(private/"other")), "1.1.4")


def test_flatpak_requires_explicit_window_after_restart_isolated_from_native(private, monkeypatch):
    calls = []
    native = Bridge(lambda *_: {"ok":True}, installation_id="native", route="native").start()
    monkeypatch.setenv("CADWIZ_FLATPAK", "1")
    monkeypatch.setenv("CADWIZ_FLATPAK_INSTALLATION", "flatpak")
    old = Bridge(lambda tool,args: calls.append(tool) or {"ok":True}, installation_id="flatpak", route="flatpak").start()
    try:
        assert not server.call("inspect_document", {})["ok"]
        old.select_current()
        assert server.call("inspect_document", {})["ok"]
        assert server._bridge()["instance_id"] == old.identity["instance_id"]
        assert native.identity["instance_id"] not in [x["instance_id"] for x in server._bridges()]
    finally:
        old.stop()
        native.stop()
    other = Bridge(lambda tool,args: calls.append(tool) or {"ok":True}, installation_id="flatpak", route="flatpak").start()
    try:
        monkeypatch.setattr(server,"_process_exited",lambda _: pytest.fail("Never test sandbox PID against host"))
        assert not server.call("edit_object", {})["ok"]
        assert not server.call("inspect_document", {})["ok"]
        assert calls == ["inspect_document"]
        other.select_current()
        assert server.call("inspect_document", {})["ok"]
        monkeypatch.setenv("CADWIZ_FREECAD_PID", str(other.identity["pid"]))
        assert not server.call("inspect_document", {})["ok"]
    finally:
        other.stop()


def test_flatpak_codex_environment_is_scoped_and_undo_preserves_settings(private):
    info = {"python":"/host/python3.11","addon":"/appdata/CADWiz","route":"flatpak","installation_id":"flatpak"}
    settings = setup.config_path()
    settings.parent.mkdir()
    settings.write_text('model = "existing"\n')
    setup.connect(info)
    value = tomllib.loads(settings.read_text())
    assert value["mcp_servers"]["cadwiz"]["env"]["CADWIZ_FLATPAK"] == "1"
    assert value["mcp_servers"]["cadwiz"]["env"]["CADWIZ_FLATPAK_INSTALLATION"] == "flatpak"
    assert "CADWIZ_FLATPAK" not in setup.server_values(dict(info,route="native"))["env"]
    setup.disconnect()
    assert tomllib.loads(settings.read_text()) == {"model":"existing"}
