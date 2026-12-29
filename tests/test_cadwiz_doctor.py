# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
from CADWiz.integrations.cadwiz_plugin.doctor import inspect


def test_broken_install_is_diagnosed_without_loading_it(tmp_path):
    addon = tmp_path / "Mod/CADWiz"
    addon.mkdir(parents=True)
    (addon / "InitGui.py").write_text("raise RuntimeError('PRIVATE_TOKEN')")
    result = inspect(tmp_path)
    assert result["installations"][0]["problems"]
    assert not result["startup_verified"]
    assert "PRIVATE_TOKEN" not in str(result)
    assert str(tmp_path) not in str(result)


def test_duplicate_installs_and_backups_preserved(tmp_path):
    for name in ("CADWiz", "AI-FreeCAD", "CADWiz-backup"):
        addon = tmp_path / "Mod" / name
        addon.mkdir(parents=True)
        (addon / "InitGui.py").write_text("broken python !")
    # AIFreeCAD is a historical install ID too.
    result = inspect(tmp_path)
    assert len(result["installations"]) == 2
    assert any("Multiple" in issue for issue in result["issues"])
    assert result["loadable_backups"] == 1
    assert any("startup code" in issue for issue in result["issues"])
    assert (tmp_path / "Mod/CADWiz-backup/InitGui.py").exists()
    assert all(not item.get("startup_verified") for item in result["installations"])


def test_unknown_active_directory_never_reports_verified_startup(monkeypatch, tmp_path):
    monkeypatch.setattr("CADWiz.integrations.cadwiz_plugin.doctor.candidate_mod_dirs", lambda: [tmp_path])
    result = inspect()
    assert result["directory_confidence"] == "undetermined"
    assert result["issues"]


def test_unreadable_directory_is_reported_without_personal_path(monkeypatch, tmp_path):
    from pathlib import Path
    mod = tmp_path / 'Mod'
    mod.mkdir()
    original = Path.iterdir
    def denied(path):
        if path == mod:
            raise PermissionError('PRIVATE_PATH')
        return original(path)
    monkeypatch.setattr(Path, 'iterdir', denied)
    result = inspect(tmp_path)
    assert any('could not be inspected' in issue for issue in result['issues'])
    assert 'PRIVATE_PATH' not in str(result)


def test_startup_warning_is_read_only_and_flags_versioned_duplicate(tmp_path):
    from CADWiz.integrations.cadwiz_plugin.doctor import reconciliation_warning
    canonical = tmp_path / 'Mod/CADWiz'
    source = canonical / 'src/integrations/cadwiz_plugin'
    source.mkdir(parents=True)
    (canonical / 'InitGui.py').write_text('pass')
    (source / 'addon.py').write_text('pass')
    assert reconciliation_warning(tmp_path) == ''
    duplicate = tmp_path / 'Mod/cadwiz-1.1.3'
    duplicate.mkdir()
    (duplicate / 'owner.FCStd').write_bytes(b'owner')
    assert 'No files were moved' in reconciliation_warning(tmp_path)
    assert (duplicate / 'owner.FCStd').read_bytes() == b'owner'
    assert canonical.exists()
