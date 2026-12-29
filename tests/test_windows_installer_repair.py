# SPDX-License-Identifier: LGPL-2.1-or-later
"""Filesystem/command stand-ins. These do not claim a native FreeCAD install."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_installer', ROOT / 'scripts/windows_installer.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


@pytest.fixture
def area(tmp_path):
    root = tmp_path / "Jonny Miskelly [test] O'Neil"
    source = root / 'Extracted Package'
    (source / 'freecad/CADWiz/integrations/cadwiz_plugin').mkdir(parents=True)
    (source / 'freecad/CADWiz/init_gui.py').write_text('from .integrations.cadwiz_plugin.addon import register\n')
    (source / 'freecad/CADWiz/integrations/cadwiz_plugin/addon.py').write_text('# fixture\n')
    (source / 'README.md').write_text('fixture package')
    (source / 'tests').mkdir(); (source / 'tests/not-installed.py').write_text('only what FreeCAD needs is installed')
    profile = root / 'Roaming/FreeCAD/v1-1'; mod = profile / 'Mod'
    data = root / 'Local/CADWiz'
    info = {'version': '1.1.4', 'user_data': str(profile), 'mod_dir': str(mod)}
    return SimpleNamespace(root=root, source=source, mod=mod, data=data, info=info)


def before_1_2_0(folder):
    """The folder shape CADWiz had up to 1.1.3."""
    (folder / 'src/integrations/cadwiz_plugin').mkdir(parents=True)
    (folder / 'InitGui.py').write_text('from integrations.cadwiz_plugin.addon import register\n')
    (folder / 'src/integrations/cadwiz_plugin/addon.py').write_text('# fixture\n')
    (folder / 'important.txt').write_text('older package')


def install(area, **kwargs):
    return installer.install(area.source, area.info, area.mod, area.data,
                             prerequisite=lambda _: None, make_shortcuts=lambda *args: [],
                             running=lambda: False, **kwargs)


@pytest.mark.parametrize('version', [('1','1','4'), ('1','1','3'), ('1','10','0'), ('2','0','0')])
def test_documented_version_detection_uses_api_not_folder_name(area, version):
    app = SimpleNamespace(Version=lambda: version, getUserAppDataDir=lambda: str(area.mod.parent))
    found = installer.discover(app)
    assert found['mod_dir'] == str(area.mod) and found['version'] == '.'.join(version)


def test_missing_old_freecad_and_no_directory_are_explicit(area):
    with pytest.raises(installer.SetupError, match='1.1'):
        installer.discover(SimpleNamespace(Version=lambda: ['0','21','2']))
    found = installer.discover(SimpleNamespace(Version=lambda: ['1','1','4'], getUserAppDataDir=lambda: ''))
    with pytest.raises(installer.SetupError, match='Open FreeCAD once'):
        installer.destination(found)
    assert not area.mod.exists()


def test_profile_spaces_and_successful_verified_install_preserve_other_files(area):
    area.mod.mkdir(parents=True)
    other = area.mod / 'Unrelated'; other.mkdir(); (other / 'InitGui.py').write_text('owner module')
    area.data.mkdir(parents=True); prefs = area.data / 'preferences.json'; prefs.write_text('owner preferences')
    assistant = area.root / 'claude_desktop_config.json'; assistant.write_text('{"owner":true}')
    receipt = install(area)
    assert installer.owned_addon(area.mod / 'CADWiz', receipt['installation_id'])
    assert (other / 'InitGui.py').read_text() == 'owner module'
    assert prefs.read_text() == 'owner preferences' and assistant.read_text() == '{"owner":true}'
    assert receipt['freecad_version'] == '1.1.4'


@pytest.mark.parametrize('kind', ['relative', 'wrong_name', 'wrong_profile', 'file'])
def test_invalid_destination_is_rejected_before_install(area, kind):
    paths = {'relative': Path('Mod'), 'wrong_name': area.mod.parent / 'bin',
             'wrong_profile': area.root / 'Other/Mod', 'file': area.mod}
    if kind == 'file':
        area.mod.parent.mkdir(parents=True); area.mod.write_text('owner file')
    with pytest.raises(installer.SetupError):
        installer.destination(area.info, paths[kind])
    assert not area.data.exists()


def test_manual_fallback_requires_real_freecad_config(area):
    info = dict(area.info, user_data=None, mod_dir=None)
    with pytest.raises(installer.SetupError): installer.destination(info, area.mod)
    area.mod.parent.mkdir(parents=True)
    (area.mod.parent / 'user.cfg').write_text('<unrelated/>')
    with pytest.raises(installer.SetupError): installer.destination(info, area.mod)
    (area.mod.parent / 'user.cfg').write_text('<FCParameters/>')
    assert installer.destination(info, area.mod) == area.mod


def test_repeated_install_keeps_prior_addon_outside_mod(area):
    first = install(area)
    (area.mod / 'CADWiz/owner-model.FCStd').write_bytes(b'owner fixture')
    (area.source / 'README.md').write_text('new fixture package')
    second = install(area)
    assert first['installation_id'] != second['installation_id']
    backup = Path(second['backup'])
    assert area.mod not in backup.parents
    assert (backup / 'owner-model.FCStd').read_bytes() == b'owner fixture'
    assert (area.mod / 'CADWiz/README.md').read_text() == 'new fixture package'
    assert len([p for p in area.mod.iterdir() if p.is_dir()]) == 1


def test_legacy_target_can_upgrade_but_foreign_or_duplicate_is_preserved(area):
    target = area.mod / 'CADWiz'; target.mkdir(parents=True)
    (target / 'InitGui.py').write_text('unrelated startup')
    with pytest.raises(installer.SetupError, match='unrecognized'): install(area)
    assert (target / 'InitGui.py').read_text() == 'unrelated startup'
    shutil.rmtree(target)
    before_1_2_0(area.mod / 'AI-FreeCAD')
    with pytest.raises(installer.SetupError, match='Another CADWiz'): install(area)
    assert (area.mod / 'AI-FreeCAD/important.txt').is_file()


def test_legacy_addon_without_receipt_is_backed_up(area):
    before_1_2_0(area.mod / 'CADWiz')
    (area.mod / 'CADWiz/owner-model.FCStd').write_bytes(b'owner fixture')
    receipt = install(area)
    backup, target = Path(receipt['backup']), area.mod / 'CADWiz'
    assert (backup / 'owner-model.FCStd').read_bytes() == b'owner fixture' and area.mod not in backup.parents
    # One copy only: nothing of the older shape is left where FreeCAD would also start it.
    assert (target / 'freecad/CADWiz/init_gui.py').is_file()
    assert not (target / 'InitGui.py').exists() and not (target / 'src').exists() and not (target / 'tests').exists()


def test_prerequisite_failure_leaves_existing_installation_untouched(area):
    receipt = install(area); before = (area.data / 'install.json').read_bytes()
    def fail(_): raise installer.SetupError('fixture prerequisite failure')
    with pytest.raises(installer.SetupError):
        installer.install(area.source, area.info, area.mod, area.data, prerequisite=fail, running=lambda: False)
    assert (area.data / 'install.json').read_bytes() == before
    assert installer.owned_addon(area.mod / 'CADWiz', receipt['installation_id'])


def test_commit_failure_restores_old_addon_record_and_manager(area):
    receipt = install(area); original = (area.data / 'install.json').read_bytes()
    helper = (area.data / 'windows_installer.py').read_bytes()
    (area.source / 'README.md').write_text('changed fixture')
    def fail(source, target):
        if Path(target).name == 'uninstall_windows.ps1': raise OSError('fixture copy failure')
        os.replace(source, target)
    with pytest.raises(OSError, match='fixture'):
        install(area, replace=fail)
    assert installer.owned_addon(area.mod / 'CADWiz', receipt['installation_id'])
    assert (area.mod / 'CADWiz/README.md').read_text() == 'fixture package'
    assert (area.data / 'install.json').read_bytes() == original
    assert (area.data / 'windows_installer.py').read_bytes() == helper


def test_modified_manager_is_backed_up_and_repaired_but_open_freecad_blocks(area):
    install(area)
    manager = area.data / 'windows_installer.py'; manager.write_text('owner changes')
    receipt = install(area)
    assert manager.read_bytes() == Path(installer.__file__).read_bytes()
    assert any(p.read_text() == 'owner changes' for p in Path(receipt['recovery_backup']).glob('file-*'))
    with pytest.raises(installer.SetupError, match='FreeCAD is open'):
        installer.install(area.source, area.info, area.mod, area.data, running=lambda: True)


def test_uninstall_keeps_models_preferences_and_every_unrelated_module(area):
    receipt = install(area)
    (area.mod / 'CADWiz/owner-model.FCStd').write_bytes(b'owned model')
    other = area.mod / 'Other'; other.mkdir(); (other / 'keep.txt').write_text('keep')
    prefs = area.data / 'preferences.json'; prefs.write_text('keep prefs')
    result = installer.uninstall(area.data, running=lambda: False)
    assert not (area.mod / 'CADWiz').exists() and (other / 'keep.txt').read_text() == 'keep'
    assert prefs.read_text() == 'keep prefs'
    assert (Path(result['preserved'][0]) / 'owner-model.FCStd').read_bytes() == b'owned model'
    with pytest.raises(installer.SetupError, match='No CADWiz'):
        installer.uninstall(area.data, running=lambda: False)


@pytest.mark.parametrize('tamper', ['addon', 'id', 'shortcut'])
def test_tampered_uninstall_record_fails_closed(area, tamper):
    receipt = install(area)
    if tamper == 'addon': receipt['addon'] = str(area.root)
    elif tamper == 'id': receipt['installation_id'] = 'wrong'
    else: receipt['shortcuts'] = [str(area.root / 'unrelated.txt')]
    (area.data / 'install.json').write_text(json.dumps(receipt))
    with pytest.raises(installer.SetupError): installer.uninstall(area.data, running=lambda: False)
    assert (area.mod / 'CADWiz/README.md').is_file()


def test_helper_command_failure_is_a_prerequisite_error(area, monkeypatch):
    monkeypatch.setattr(installer.subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=1, stderr='fixture helper error', stdout=''))
    with pytest.raises(installer.SetupError, match='could not be verified'):
        installer.check_helper(area.source)


def test_receipt_failure_restores_existing_installation(area, monkeypatch):
    first = install(area)
    before = (area.data / 'install.json').read_bytes()
    original = installer.write_json
    def fail_receipt(path, value):
        if Path(path) == area.data / 'install.json':
            raise OSError('fixture receipt failure')
        return original(path, value)
    monkeypatch.setattr(installer, 'write_json', fail_receipt)
    with pytest.raises(OSError, match='fixture receipt'):
        install(area)
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])
    assert (area.data / 'install.json').read_bytes() == before


def test_reinstall_after_uninstall_reuses_only_verified_manager_files(area):
    install(area)
    installer.uninstall(area.data, running=lambda: False)
    assert json.loads((area.data / 'install.json').read_text())['state'] == 'uninstalled'
    receipt = install(area)
    assert installer.owned_addon(area.mod / 'CADWiz', receipt['installation_id'])
    installer.uninstall(area.data, running=lambda: False)
    (area.data / 'windows_installer.py').write_text('owner modified manager')
    result = install(area)
    assert result['recovery_backup']
    assert any(p.read_text() == 'owner modified manager' for p in Path(result['recovery_backup']).glob('file-*'))


def test_wizard_registration_failure_rolls_back_addon_and_manager(area):
    original = install(area)
    receipt = (area.data / 'install.json').read_bytes()
    def refuse(_):
        raise installer.SetupError('unrelated Apps registration')
    with pytest.raises(installer.SetupError, match='unrelated Apps'):
        install(area, commit=refuse)
    assert installer.owned_addon(area.mod / 'CADWiz', original['installation_id'])
    assert (area.data / 'install.json').read_bytes() == receipt


def test_wizard_registration_is_undone_if_receipt_cannot_commit(area, monkeypatch):
    first = install(area); state = []
    original = installer.write_json
    def write(path, value):
        if Path(path) == area.data / 'install.json': raise OSError('fixture receipt')
        return original(path, value)
    def commit(_):
        state.append('registered')
        return lambda: state.clear()
    monkeypatch.setattr(installer, 'write_json', write)
    with pytest.raises(OSError, match='fixture receipt'): install(area, commit=commit)
    assert state == []
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])


def test_addon_manager_nested_installation_is_backed_up(area):
    target = area.mod / 'CADWiz'; target.mkdir(parents=True)
    before_1_2_0(target / 'CADWiz')
    (target / 'owner-model.FCStd').write_bytes(b'owner fixture')
    receipt = install(area)
    assert (Path(receipt['backup']) / 'owner-model.FCStd').read_bytes() == b'owner fixture'
    assert (Path(receipt['backup']) / 'CADWiz/important.txt').is_file()


def test_orphan_helper_without_receipt_repairs_and_preserves_bytes(area):
    area.data.mkdir(parents=True)
    helper = area.data / 'windows_installer.py'
    helper.write_bytes(b'old interrupted setup')
    prefs = area.data / 'preferences.json'; prefs.write_bytes(b'keep preferences')
    receipt = install(area)
    assert receipt['recovered_setup_files'] == [str(helper)]
    assert any(p.read_bytes() == b'old interrupted setup' for p in Path(receipt['recovery_backup']).glob('file-*'))
    assert prefs.read_bytes() == b'keep preferences'


def test_recovered_modified_helper_is_restored_on_later_failure(area):
    first = install(area)
    helper = area.data / 'windows_installer.py'; helper.write_bytes(b'custom old helper')
    before = (area.data / 'install.json').read_bytes()
    def fail(_):
        raise OSError('registration failure')
    with pytest.raises(OSError, match='registration failure'):
        install(area, commit=fail)
    assert helper.read_bytes() == b'custom old helper'
    assert (area.data / 'install.json').read_bytes() == before
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])


def test_directory_at_helper_path_is_never_replaced(area):
    (area.data / 'windows_installer.py').mkdir(parents=True)
    with pytest.raises(installer.SetupError, match='preserved'):
        install(area)
    assert (area.data / 'windows_installer.py').is_dir()


@pytest.mark.parametrize('owned', [True, False])
def test_stale_uninstall_shortcut_repaired_only_for_cadwiz_target(area, owned):
    link = area.root / 'Start Menu/Programs/CADWiz/Uninstall CADWiz.lnk'
    link.parent.mkdir(parents=True)
    identity = str(area.data / 'windows_wizard.py') if owned else 'unrelated app'
    original = b'fixture shortcut ' + identity.encode('utf-16-le')
    link.write_bytes(original)
    def prepare(specs, stage, helper):
        replacement = stage / 'new.lnk'; replacement.write_bytes(b'new shortcut')
        return [(replacement, link)]
    def run():
        return installer.install(area.source, area.info, area.mod, area.data,
            specs=[{'path': str(link)}], prerequisite=lambda _: None,
            make_shortcuts=prepare, running=lambda: False)
    if owned:
        receipt = run()
        assert link.read_bytes() == b'new shortcut'
        assert any(p.read_bytes() == original for p in Path(receipt['recovery_backup']).glob('file-*'))
    else:
        with pytest.raises(installer.SetupError, match='preserved'): run()
        assert link.read_bytes() == original


@pytest.mark.parametrize('failure', ['disk-full', 'access-denied', 'file-locked', 'corrupt-stage', 'corrupt-backup'])
def test_storage_failure_preserves_old_installation(area, monkeypatch, failure):
    import errno
    first = install(area)
    record = (area.data / 'install.json').read_bytes()
    manager = (area.data / 'windows_installer.py').read_bytes()
    (area.mod / 'CADWiz/owner-model.FCStd').write_bytes(b'private model')
    prefs = area.data / 'preferences.json'; prefs.write_bytes(b'private preferences')
    (area.source / 'README.md').write_text('replacement package')
    copy2 = installer.shutil.copy2
    def copied(source, dest, *args, **kwargs):
        staging = '.cadwiz-stage-' in str(dest)
        if staging and failure == 'disk-full': raise OSError(errno.ENOSPC, 'simulated disk full')
        result = copy2(source, dest, *args, **kwargs)
        if staging and failure == 'corrupt-stage' and Path(dest).name == 'README.md':
            Path(dest).write_bytes(b'corrupt copy')
        if failure == 'corrupt-backup' and Path(dest).name.startswith('file-'):
            Path(dest).write_bytes(b'corrupt backup')
        return result
    def replace(source, dest):
        if Path(dest).name == 'uninstall_windows.ps1' and failure in {'access-denied', 'file-locked'}:
            raise PermissionError(errno.EACCES, 'simulated sharing violation or access denied')
        os.replace(source, dest)
    monkeypatch.setattr(installer.shutil, 'copy2', copied)
    with pytest.raises((OSError, installer.SetupError)): install(area, replace=replace)
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])
    assert (area.mod / 'CADWiz/README.md').read_text() == 'fixture package'
    assert (area.mod / 'CADWiz/owner-model.FCStd').read_bytes() == b'private model'
    assert (area.data / 'install.json').read_bytes() == record
    assert (area.data / 'windows_installer.py').read_bytes() == manager
    assert prefs.read_bytes() == b'private preferences'


@pytest.mark.parametrize('broken', ['missing-init', 'missing-addon', 'invalid-receipt'])
def test_bad_package_or_record_preserves_working_install(area, broken):
    first = install(area)
    if broken == 'missing-init': (area.source / 'freecad/CADWiz/init_gui.py').unlink()
    elif broken == 'missing-addon': (area.source / 'freecad/CADWiz/integrations/cadwiz_plugin/addon.py').unlink()
    else: (area.data / 'install.json').write_bytes(b'{interrupted record')
    record = (area.data / 'install.json').read_bytes()
    with pytest.raises(installer.SetupError): install(area)
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])
    assert (area.data / 'install.json').read_bytes() == record


def test_freecad_opening_during_setup_preserves_install(area):
    first = install(area); record = (area.data / 'install.json').read_bytes()
    observations = iter([False, True])
    with pytest.raises(installer.SetupError, match='opened during setup'):
        installer.install(area.source, area.info, area.mod, area.data, prerequisite=lambda _: None,
            make_shortcuts=lambda *args: [], running=lambda: next(observations))
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])
    assert (area.data / 'install.json').read_bytes() == record


def test_concurrent_helper_edit_is_preserved_and_addon_restored(area):
    first = install(area); helper = area.data / 'windows_installer.py'
    def concurrent_edit(_): helper.write_bytes(b'concurrent external edit')
    with pytest.raises(installer.SetupError, match='changed during installation'):
        installer.install(area.source, area.info, area.mod, area.data, prerequisite=concurrent_edit,
            make_shortcuts=lambda *args: [], running=lambda: False)
    assert helper.read_bytes() == b'concurrent external edit'
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])


def test_verification_timeout_preserves_install(area, monkeypatch):
    first = install(area); record = (area.data / 'install.json').read_bytes()
    def timeout(*args, **kwargs): raise installer.subprocess.TimeoutExpired('helper', 180)
    monkeypatch.setattr(installer.subprocess, 'run', timeout)
    with pytest.raises(installer.subprocess.TimeoutExpired):
        installer.install(area.source, area.info, area.mod, area.data, running=lambda: False)
    assert installer.owned_addon(area.mod / 'CADWiz', first['installation_id'])
    assert (area.data / 'install.json').read_bytes() == record


def test_unicode_profile_and_package_paths(area):
    root = area.root / 'Profile-\u00e9-\u8bbe\u8ba1'
    source = root / 'Package/CADWiz'; shutil.copytree(area.source, source)
    mod = root / 'FreeCAD/Mod'; data = root / 'CADWiz setup'
    info = dict(area.info, user_data=str(mod.parent), mod_dir=str(mod))
    result = installer.install(source, info, mod, data, prerequisite=lambda _: None,
                              make_shortcuts=lambda *args: [], running=lambda: False)
    assert installer.owned_addon(mod / 'CADWiz', result['installation_id'])


def test_windows_versioned_duplicate_is_preserved_outside_mod(area):
    old = area.mod / 'cadwiz-1.1.3'
    before_1_2_0(old / 'CADWiz')
    (old / 'owner.FCStd').write_bytes(b'owner')
    # On Windows the case-insensitive canonical target may be the manager folder.
    manager = area.mod / 'cadwiz' / 'cadwiz-release-1.1.3' / 'CADWiz'
    before_1_2_0(manager)
    receipt = install(area)
    records = json.loads(Path(receipt['duplicate_recovery_manifest']).read_text())
    assert len(list(area.mod.iterdir())) == 1
    assert any((Path(r['backup']) / 'owner.FCStd').is_file() and
               (Path(r['backup']) / 'owner.FCStd').read_bytes() == b'owner' for r in records)
    assert all(area.mod not in Path(r['backup']).parents for r in records)


def test_windows_versioned_duplicate_restored_when_install_fails(area):
    old = area.mod / 'cadwiz-1.1.3'
    before_1_2_0(old / 'CADWiz')
    (old / 'owner.FCStd').write_bytes(b'owner')
    def fail(_):
        raise RuntimeError('fixture commit failure')
    with pytest.raises(RuntimeError, match='fixture commit'):
        install(area, commit=fail)
    assert (old / 'owner.FCStd').read_bytes() == b'owner'
    assert not (area.mod / 'CADWiz').exists()


def test_windows_unidentified_versioned_folder_is_preserved(area):
    old = area.mod / 'cadwiz-1.1.3'
    old.mkdir(parents=True)
    (old / 'owner.FCStd').write_bytes(b'owner')
    with pytest.raises(installer.SetupError, match='unverified'):
        install(area)
    assert (old / 'owner.FCStd').read_bytes() == b'owner'
