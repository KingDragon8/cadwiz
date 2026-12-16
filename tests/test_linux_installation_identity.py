# SPDX-License-Identifier: LGPL-2.1-or-later
"""Regression fixtures: no native FreeCAD/Flatpak qualification is implied."""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from integrations.cadwiz_plugin import install_setup as setup, setup_startup
from integrations.cadwiz_plugin.linux_discovery import discover

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def area(tmp_path, monkeypatch):
    monkeypatch.setenv("CADWIZ_SETUP_DIR", str(tmp_path/"state"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path/"codex"))
    def register(name, *, select=False, version="1.1.3", route="native", python=None):
        addon = tmp_path/name/"Mod/CADWiz"
        launcher = addon/"src/integrations/cadwiz_plugin/server.py"
        launcher.parent.mkdir(parents=True, exist_ok=True)
        launcher.touch()
        py = python or tmp_path/name/"python"
        py.touch()
        return setup.record_runtime(addon, py, version, profile=addon.parent.parent,
                                    route=route, installation=tmp_path/name, select=select)
    return register


def test_second_installation_never_overwrites_or_repairs_selected_runtime(area):
    first = area("apt")
    setup.connect(first)
    config = setup.config_path().read_bytes()
    runtime = (setup.data_dir()/"runtime.json").read_bytes()
    other = area("appimage", route="appimage")
    assert first["installation_id"] != other["installation_id"]
    assert len(list((setup.data_dir()/"runtimes").glob("*.json"))) == 2
    assert setup.repair_owned(other)["code"] == "CW-SETUP-OTHER-INSTALL"
    assert setup.config_path().read_bytes() == config
    assert (setup.data_dir()/"runtime.json").read_bytes() == runtime
    setup.select_runtime(other)
    setup.connect(other)
    assert setup.runtime()["installation_id"] == other["installation_id"]
    assert setup.repair_owned(first)["code"] == "CW-SETUP-OTHER-INSTALL"


def test_stale_selection_is_not_silently_replaced_and_unsupported_is_not_registered(area):
    first = area("apt")
    Path(first["python"]).unlink()
    with pytest.raises(ValueError, match="RUNTIME"):
        setup.runtime()
    other = area("different")
    assert not setup.is_selected(other)
    with pytest.raises(ValueError, match="FREECAD"):
        area("old", version="1.0.0")
    assert len(list((setup.data_dir()/"runtimes").glob("*.json"))) == 2


def test_same_installation_upgrade_and_legacy_migration(area):
    first = area("apt")
    legacy = {k: first[k] for k in ("python", "addon", "version", "freecad_version")}
    (setup.data_dir()/"runtime.json").write_text(json.dumps(legacy))
    second = area("apt", version="1.1.5")
    assert setup.is_selected(second)
    assert setup.runtime()["freecad_version"] == "1.1.5"


def test_appimage_identity_does_not_depend_on_interpreter_or_mount(area, tmp_path):
    first = area("image", route="appimage")
    host = tmp_path/"other-python"
    second = area("image", route="appimage", python=host)
    assert first["installation_id"] == second["installation_id"]
    assert setup.runtime()["python"] == str(host)


def test_linux_inventory_reports_routes_without_running_discovered_images(tmp_path, monkeypatch):
    monkeypatch.delenv("APPIMAGE", raising=False)
    downloads = tmp_path/"Downloads"; downloads.mkdir()
    image = downloads/"FreeCAD 1.1.AppImage"
    image.write_text("not executable")
    def query(args):
        if args[0] == "dpkg-query":
            return ["freecad\t1.0.0-1\tinstall ok installed",
                    "freecad-python3\t1.0.0-1\tinstall ok installed"]
        return ["org.freecad.FreeCAD\t1.1.3"] if "--user" in args else []
    result = discover(home=tmp_path, query=query)
    assert {x["route"] for x in result} == {"apt", "flatpak", "appimage"}
    assert result[0]["qualification"] == "below FreeCAD 1.1 minimum"
    assert all("path" not in x and "identity" not in x for x in result)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux shell fixture")
@pytest.mark.parametrize("alias,old,expected", [(False,False,2),(True,False,0),(False,True,0)])
def test_linux_installer_requires_explicit_choice_for_two_real_candidates(tmp_path, alias, old, expected):
    bins = tmp_path/"bin"; bins.mkdir()
    out = tmp_path/"selected"
    a = bins/"freecad-python"; b = bins/"python3"
    def stub(path, probe):
        path.write_text('#!/bin/bash\nif [ "$1" = -c ]; then exit '+str(probe)+'; fi\n'
                        'printf "%s" "$0" > "$OUT"\n')
        path.chmod(0o755)
    stub(a, int(old))
    if alias:
        b.symlink_to(a)
    else:
        stub(b, 0)
    env = dict(os.environ, PATH=str(bins)+os.pathsep+os.environ["PATH"], OUT=str(out))
    env.pop("FREECAD_PY", None); env.pop("MOD_DIR", None)
    result = subprocess.run(["bash",str(ROOT/"scripts/install.sh")], env=env, capture_output=True)
    assert result.returncode == expected
    assert out.exists() == (expected == 0)


def test_flatpak_startup_does_not_register_or_repair_host(area, tmp_path, monkeypatch):
    first = area("native")
    monkeypatch.setenv("FLATPAK_ID", "org.freecad.FreeCAD")
    monkeypatch.setattr(setup_startup.threading, "Thread", lambda target, **kw: SimpleNamespace(start=target))
    app = SimpleNamespace(Version=lambda: ["1","1","3"],
                          getHomePath=lambda: str(tmp_path/"flatpak"),
                          getUserAppDataDir=lambda: str(tmp_path/"profile"))
    setup_startup.start(app)
    assert "CW-SETUP-FLATPAK" in setup_startup.status["message"]
    assert setup_startup.current_runtime is None
    assert setup.runtime()["installation_id"] == first["installation_id"]


def test_failed_explicit_codex_switch_restores_previous_selection(area):
    first = area("apt")
    other = area("different")
    setup.config_path().parent.mkdir(parents=True)
    setup.config_path().write_text("invalid = [")
    with pytest.raises(ValueError):
        setup.connect_selected(other)
    assert setup.runtime()["installation_id"] == first["installation_id"]
    assert setup.config_path().read_text() == "invalid = ["


def test_appimage_host_python_skips_preferred_extracted_interpreter(tmp_path, monkeypatch):
    import os
    extracted = tmp_path/"appimage_extracted"/"usr/bin"
    host = tmp_path/"host/bin"
    for folder in (extracted,host):
        folder.mkdir(parents=True)
        (folder/"python3.11").touch()
    monkeypatch.setenv("APPDIR", str(extracted.parents[1]))
    monkeypatch.setenv("PATH", str(extracted)+os.pathsep+str(host))
    candidates = setup_startup.runtime_candidates(extracted.parent,"appimage")
    assert extracted/"python3.11" not in candidates
    assert host/"python3.11" in candidates
