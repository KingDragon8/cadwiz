# SPDX-License-Identifier: LGPL-2.1-or-later
"""Filesystem/registration acceptance, not a substitute for real Mac GUI tests."""
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from CADWiz.integrations.cadwiz_plugin import installation as ins
from CADWiz.integrations.cadwiz_plugin import addon
from CADWiz.integrations.cadwiz_plugin.doctor import inspect

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def source(tmp_path):
    result = tmp_path/'source'
    result.mkdir()
    for name in ins.ESSENTIAL:
        p = result/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('pass\n')
    return result


def older(folder):
    """The folder shape CADWiz had up to 1.1.3."""
    plugin = folder/'src/integrations/cadwiz_plugin'
    plugin.mkdir(parents=True)
    (folder/'InitGui.py').write_text('pass')
    (plugin/'addon.py').write_text('pass')
    (plugin/'__init__.py').write_text('CADWIZ_VERSION = "1.1.3"')


def test_an_update_from_the_older_shape_leaves_one_copy_and_can_be_undone(source, tmp_path):
    data = tmp_path/'profile'
    older(data/'Mod/CADWiz')
    (data/'Mod/CADWiz/Sue.FCStd').write_bytes(b'owner model')
    result = ins.install(source, data)
    target = data/'Mod/CADWiz'
    assert (target/'freecad/CADWiz/init_gui.py').is_file() and not (target/'InitGui.py').exists() and not (target/'src').exists()
    after = inspect(data)
    assert len(after['installations']) == 1 and not after['installations'][0]['problems'] and after['loadable_backups'] == 0
    ins.rollback(Path(result['rollback_manifest']))
    assert (target/'Sue.FCStd').read_bytes() == b'owner model' and (target/'InitGui.py').is_file()


@pytest.mark.parametrize('old_name', ['CADWiz', 'cadwiz'])
def test_clean_upgrade_and_rollback_preserve_user_files(source, tmp_path, old_name):
    data = tmp_path/'FreeCAD v1-1'
    first = ins.install(source, data)
    assert first['files_verified'] and not first['startup_verified']
    target = data/'Mod/CADWiz'
    if old_name != 'CADWiz':
        # Case-only rename uses a temporary name on case-insensitive filesystems.
        target.rename(data/'Mod/intermediate')
        (data/'Mod/intermediate').rename(data/'Mod'/old_name)
    previous = data/'Mod'/old_name
    (previous/'Sue.FCStd').write_bytes(b'owner model')
    settings = data/'user.cfg'
    settings.write_bytes(b'preferences')
    other = data/'Mod/OtherAddon'
    other.mkdir()
    (other/'InitGui.py').write_text('pass')
    result = ins.install(source, data)
    assert len(list((data/'Mod').iterdir())) == 2
    manifest = json.loads(Path(result['rollback_manifest']).read_text())
    assert Path(manifest['previous'][0]['backup']).parent.parent == data/'CADWiz-backups'
    assert (Path(manifest['previous'][0]['backup'])/'Sue.FCStd').read_bytes() == b'owner model'
    ins.rollback(Path(result['rollback_manifest']))
    assert (previous/'Sue.FCStd').read_bytes() == b'owner model'
    assert settings.read_bytes() == b'preferences'
    assert (other/'InitGui.py').exists()


def test_neil_nested_partial_clone_and_backups_recover(source, tmp_path):
    data = tmp_path/'profile'
    nested = data/'Mod/cadwiz/cadwiz-release-0.9.1/CADWiz'
    older(nested)
    abandoned = data/'Mod/cadwiz.backup.interrupted'
    shutil.copytree(source, abandoned)
    (data/'Mod/cadwiz/.git').mkdir()
    before = inspect(data)
    assert before['loadable_backups'] == 1
    assert any('Nested' in issue for issue in before['installations'][0]['problems'])
    result = ins.install(source, data)
    assert result['previous_installations'] == 2
    after = inspect(data)
    assert len(after['installations']) == 1 and after['loadable_backups'] == 0
    assert after['installations'][0]['method'] == 'current-layout'
    assert not after['startup_verified']


def test_stage_failure_keeps_old_install(source, tmp_path, monkeypatch):
    data = tmp_path/'profile'
    ins.install(source, data)
    old = ins.hashes(data/'Mod/CADWiz')
    monkeypatch.setattr(ins.shutil, 'copy2', lambda *a, **k: (_ for _ in ()).throw(OSError('disk full')))
    with pytest.raises(OSError):
        ins.install(source, data)
    assert ins.hashes(data/'Mod/CADWiz') == old
    assert not (data/'.cadwiz-install.lock').exists()


def test_post_install_failure_restores_original(source, tmp_path, monkeypatch):
    data = tmp_path/'profile'
    ins.install(source, data)
    (data/'Mod/CADWiz/owner.json').write_text('keep me')
    validate = ins.validate
    def fail_active(p):
        if p == data/'Mod/CADWiz':
            raise ValueError('post-activation failure')
        return validate(p)
    monkeypatch.setattr(ins, 'validate', fail_active)
    with pytest.raises(ValueError):
        ins.install(source, data)
    assert (data/'Mod/CADWiz/owner.json').read_text() == 'keep me'


def test_invalid_source_lock_and_tampered_rollback_refused(source, tmp_path):
    data = tmp_path/'profile'
    data.mkdir()
    (data/'.cadwiz-install.lock').touch()
    with pytest.raises(FileExistsError):
        ins.install(source, data)
    (data/'.cadwiz-install.lock').unlink()
    result = ins.install(source, data)
    (data/'Mod/CADWiz/owner.FCStd').write_text('new work')
    with pytest.raises(ValueError, match='changed'):
        ins.rollback(Path(result['rollback_manifest']))
    assert (data/'Mod/CADWiz/owner.FCStd').exists()
    (source/'freecad/CADWiz/init_gui.py').write_text('broken ! python')
    with pytest.raises(SyntaxError):
        ins.install(source, data)


def test_optional_setup_and_ai_failures_do_not_block_registration(monkeypatch):
    scheduled, registered = [], []
    gui = SimpleNamespace(Workbench=object, addWorkbench=registered.append)
    monkeypatch.setattr(addon, '_workbench', None)
    monkeypatch.setattr(addon, 'import_module', lambda name: gui if name == 'FreeCADGui' else object())
    broken = lambda *a: (_ for _ in ()).throw(RuntimeError('offline or missing optional dependency'))
    monkeypatch.setitem(sys.modules, 'CADWiz.integrations.cadwiz_plugin.setup_startup', SimpleNamespace(start=broken))
    monkeypatch.setattr(addon, 'start_bridge', broken)
    monkeypatch.setattr(addon, '_schedule_panel_at_startup', lambda: scheduled.append(True))
    workbench = addon.register()
    assert registered == [workbench] and scheduled == [True]
    assert addon.register() is workbench and len(registered) == 1


def test_freecad_starts_the_workbench_through_its_own_package(monkeypatch):
    """init_gui registers once, and a failure is reported instead of stopping FreeCAD."""
    import importlib

    errors, registered = [], []
    monkeypatch.setitem(sys.modules, 'FreeCAD', SimpleNamespace(Console=SimpleNamespace(PrintError=errors.append)))
    monkeypatch.setattr(addon, 'register', lambda: registered.append(True))
    monkeypatch.delitem(sys.modules, 'CADWiz.init_gui', raising=False)
    path = list(sys.path)
    importlib.import_module('CADWiz.init_gui')
    assert registered == [True] and not errors and sys.path == path
    monkeypatch.delitem(sys.modules, 'CADWiz.init_gui')
    monkeypatch.setattr(addon, 'register', lambda: 1 / 0)
    importlib.import_module('CADWiz.init_gui')
    assert len(errors) == 1 and 'ZeroDivisionError' in errors[0]
    monkeypatch.delitem(sys.modules, 'CADWiz.init_gui')


@pytest.mark.parametrize('layout, method', [('', 'manual'), ('CADWiz', 'repository-layout')])
def test_an_older_installation_is_still_recognised(tmp_path, layout, method):
    older(tmp_path/'Mod/cadwiz'/layout)
    found = inspect(tmp_path)['installations'][0]
    assert found['method'] == method and not found['problems'] and found['version'] == '1.1.3'


def test_interrupted_installer_marker_is_reclaimed_only_after_owner_exits(tmp_path):
    import subprocess
    import sys
    script = ("import importlib.util,sys;from pathlib import Path;"
              "spec=importlib.util.spec_from_file_location('ins',sys.argv[1]);"
              "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);"
              "guard=m.acquire_install_lock(Path(sys.argv[2]));print('locked',flush=True);sys.stdin.read()")
    proc = subprocess.Popen([sys.executable, '-c', script, ins.__file__, str(tmp_path)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    try:
        assert proc.stdout.readline().strip() == 'locked'
        with pytest.raises(OSError):
            ins.acquire_install_lock(tmp_path)
    finally:
        proc.kill()
        proc.wait(timeout=10)
    lock = ins.acquire_install_lock(tmp_path)
    ins.release_install_lock(tmp_path, lock)
    assert not (tmp_path/'.cadwiz-install.lock').exists()


@pytest.mark.parametrize('manual_layout, old_shape', [('', True), ('CADWiz', True), ('cadwiz-release-1.1.3/CADWiz', True),
                                                      ('', False), ('cadwiz-1.2.0', False)])
def test_neil_versioned_zip_and_addon_manager_reconcile_and_rollback(source, tmp_path, manual_layout, old_shape):
    data = tmp_path / 'profile'
    mod = data / 'Mod'
    manual = mod / 'cadwiz-1.1.3'
    manager = mod / 'cadwiz'
    shape = older if old_shape else (lambda folder: shutil.copytree(source, folder))
    shape(manual / manual_layout)
    older(manager / 'cadwiz-release-1.1.3/CADWiz')
    (manual / 'package.xml').write_text('<package><name>CADWiz</name></package>')
    (manual / 'owner.FCStd').write_bytes(b'preserve manual work')
    (manager / 'owner.FCStd').write_bytes(b'preserve manager work')
    unrelated = mod / 'cadwiz-projects'
    unrelated.mkdir()
    (unrelated / 'model.FCStd').write_bytes(b'unrelated')
    (mod / 'manifest.json').write_bytes(b'addon manager metadata')
    expected = {p.name: ins.hashes(p) for p in (manual, manager)}
    assert len(inspect(data)['installations']) == 2
    result = ins.install(source, data)
    assert result['previous_installations'] == 2
    assert [p.name for p in ins.candidates(mod)] == ['CADWiz']
    assert len(inspect(data)['installations']) == 1
    manifest = Path(result['rollback_manifest'])
    for record in json.loads(manifest.read_text())['previous']:
        assert ins.hashes(Path(record['backup'])) == expected[Path(record['original']).name]
    assert (unrelated / 'model.FCStd').read_bytes() == b'unrelated'
    assert (mod / 'manifest.json').read_bytes() == b'addon manager metadata'
    ins.rollback(manifest)
    assert {p.name: ins.hashes(p) for p in (manual, manager)} == expected


def test_versioned_name_without_ownership_is_never_moved(source, tmp_path):
    data = tmp_path / 'profile'
    folder = data / 'Mod/cadwiz-1.1.3'
    folder.mkdir(parents=True)
    (folder / 'model.FCStd').write_bytes(b'user work')
    assert 'unverified' in str(inspect(data)['installations'][0]['problems'])
    with pytest.raises(ValueError, match='Unverified versioned'):
        ins.install(source, data)
    assert (folder / 'model.FCStd').read_bytes() == b'user work'
    assert not (data / 'Mod/CADWiz').exists()


def test_versioned_manual_workbench_recognized_without_package_xml(source, tmp_path):
    data = tmp_path / 'profile'
    folder = data / 'Mod/CADWiz-release-1.1.3'
    older(folder)
    (folder / 'InitGui.py').write_text('from integrations.cadwiz_plugin.addon import register')
    assert ins.candidates(data / 'Mod') == [folder]
    result = ins.install(source, data)
    ins.rollback(Path(result['rollback_manifest']))
    assert folder.exists()


def test_versioned_link_inside_candidate_is_preserved(source, tmp_path):
    data = tmp_path / 'profile'
    folder = data / 'Mod/cadwiz-1.1.3'
    shutil.copytree(source, folder)
    (folder / 'package.xml').write_text('<package><name>CADWiz</name></package>')
    other = tmp_path / 'personal.FCStd'
    other.write_bytes(b'private')
    try:
        (folder / 'linked.FCStd').symlink_to(other)
    except OSError:
        pytest.skip('Host does not permit creating symlinks')
    with pytest.raises(ValueError, match='Linked installation contents'):
        ins.install(source, data)
    assert other.read_bytes() == b'private'
    assert (folder / 'linked.FCStd').is_symlink()


def test_failed_duplicate_reconciliation_restores_both(source, tmp_path, monkeypatch):
    data = tmp_path / 'profile'
    mod = data / 'Mod'
    first = mod / 'cadwiz-1.1.3'
    second = mod / 'cadwiz'
    shutil.copytree(source, first)
    shutil.copytree(source, second)
    (first / 'package.xml').write_text('<package><name>CADWiz</name></package>')
    before = {p.name: ins.hashes(p) for p in (first, second)}
    validate = ins.validate
    def fail_active(path):
        if path == mod / 'CADWiz':
            raise ValueError('fixture post-activation failure')
        validate(path)
    monkeypatch.setattr(ins, 'validate', fail_active)
    with pytest.raises(ValueError, match='post-activation'):
        ins.install(source, data)
    assert {p.name: ins.hashes(p) for p in (first, second)} == before
