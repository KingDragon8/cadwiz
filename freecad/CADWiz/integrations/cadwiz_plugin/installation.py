# SPDX-License-Identifier: LGPL-2.1-or-later
"""Offline, transactional workbench installation. Never configures an assistant.

The selected FreeCAD supplies its actual data directory. Backups and staging
stay outside Mod; no installed or user files are deleted during replacement.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import stat
import xml.etree.ElementTree as ET
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ESSENTIAL = ('freecad/CADWiz/init_gui.py', 'freecad/CADWiz/integrations/cadwiz_plugin/addon.py',
             'freecad/CADWiz/integrations/cadwiz_plugin/slim_panel.py',
             'freecad/CADWiz/integrations/cadwiz_plugin/installation.py')
#: What an installation holds, out of everything in the release package.
PAYLOAD = ('freecad', 'package.xml', 'LICENSE', 'README.md', 'THIRD-PARTY-NOTICES.md')


def validate(source: Path) -> None:
    for name in ESSENTIAL:
        path = source / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Incomplete workbench: missing or linked {name}')
        ast.parse(path.read_text(encoding='utf-8-sig'), filename=name)
    for path in payload_files(source):
        if linked(path):
            raise ValueError('Linked source files require manual review; nothing was installed.')


def linked(path: Path) -> bool:
    return path.is_symlink() or (path.exists() and bool(
        getattr(path.lstat(), 'st_file_attributes', 0)
        & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024)))


def candidate_kind(name: str) -> str | None:
    name = name.casefold()
    if name in ('cadwiz', 'ai-freecad', 'aifreecad'):
        return 'legacy'
    if name.startswith(('cadwiz.backup', 'cadwiz-backup', 'cadwiz.old')):
        return 'backup'
    if re.fullmatch(r'cadwiz-(?:release-)?\d+\.\d+\.\d+(?:[-.][a-z0-9]+)*', name):
        return 'versioned'
    return None


def startups(folder: Path) -> list[tuple[Path, Path]]:
    """(add-on folder, the file FreeCAD starts) for each CADWiz in here: the current layout,
    then the one used before 1.2.0. Bounded, never follows links or runs startup code."""
    if linked(folder) or not folder.is_dir():
        return []
    inside = [child for child in sorted(folder.iterdir()) if child.is_dir() and not linked(child)]
    places = [(root, root / 'freecad/CADWiz/init_gui.py') for root in (folder, *inside)]
    places += [(root, root / 'InitGui.py') for root in dict.fromkeys((folder, folder / 'CADWiz', *(c / 'CADWiz' for c in inside)))]
    return [(root, startup) for root, startup in places
            if startup.is_file() and not any(linked(p) for p in (startup, *startup.parents) if p == root or root in p.parents)]


def versioned_identity(folder: Path) -> bool:
    """A versioned directory name alone is not proof of CADWiz ownership."""
    for root, startup in startups(folder):
        module = root / ('freecad/CADWiz' if startup.name == 'init_gui.py' else 'src') / 'integrations/cadwiz_plugin/addon.py'
        if not module.is_file() or any(linked(p) for p in (module, *module.parents)
                                       if p == root or root in p.parents):
            continue
        for metadata in (folder / 'package.xml', root / 'package.xml', root.parent / 'package.xml'):
            if metadata.parent != folder and folder not in metadata.parent.parents:
                continue
            if metadata.is_file() and not linked(metadata):
                try:
                    package = ET.parse(metadata).getroot()
                    if any(n.tag.rsplit('}', 1)[-1] == 'name' and n.text == 'CADWiz' for n in package):
                        return True
                except (ET.ParseError, OSError):
                    pass
        try:
            if 'integrations.cadwiz_plugin.addon' in startup.read_text(encoding='utf-8-sig'):
                return True
        except (OSError, UnicodeError):
            pass
    return False


def payload_files(source: Path) -> list[Path]:
    found = []
    for name in PAYLOAD:
        path = source / name
        if path.is_symlink() or path.is_file():
            found.append(path)
        elif path.is_dir():
            found += [p for p in path.rglob('*') if p.is_symlink() or p.is_file()]
    return [p for p in found if '__pycache__' not in p.parts and p.suffix not in ('.pyc', '.pyo')]


def candidates(mod: Path) -> list[Path]:
    if not mod.exists():
        return []
    result = []
    for folder in sorted(mod.iterdir()):
        kind = candidate_kind(folder.name)
        if kind is None:
            continue
        if linked(folder) or not folder.is_dir():
            raise ValueError(f'Installation candidate requires manual review: {folder.name}')
        if kind == 'versioned' and not versioned_identity(folder):
            raise ValueError(f'Unverified versioned CADWiz folder requires manual review: {folder.name}')
        if any(linked(path) for path in folder.rglob('*')):
            raise ValueError(f'Linked installation contents require manual review: {folder.name}')
        result.append(folder)
    return result


def hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}


def acquire_install_lock(user_data: Path):
    """Serialize installs, including older installers which only check the marker."""
    marker = user_data / ".cadwiz-install.lock"
    guard = user_data / ".cadwiz-install.guard"
    identity = user_data / ".cadwiz-install.identity"
    if any(path.is_symlink() for path in (marker, guard, identity)):
        raise ValueError("Linked installer lock files require manual review.")
    stream = guard.open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        identity.touch(exist_ok=True)
        try:
            os.link(identity, marker)
        except FileExistsError:
            # Only a marker from this protocol can be reclaimed. An older
            # installer may still own an unmarked lock.
            if not marker.samefile(identity):
                raise
        return stream
    except BaseException:
        stream.close()
        raise


def release_install_lock(user_data: Path, stream) -> None:
    try:
        (user_data / ".cadwiz-install.lock").unlink()
    finally:
        stream.close()


def install(source: Path, user_data: Path) -> dict:
    source = source.resolve(strict=True)
    user_data = user_data.expanduser().absolute()
    if not user_data.is_absolute() or user_data == Path(user_data.anchor):
        raise ValueError('Use the actual FreeCAD application-data directory, not a filesystem root.')
    validate(source)
    user_data.mkdir(parents=True, exist_ok=True)
    mod = user_data / 'Mod'
    if linked(mod):
        raise ValueError('A linked Mod directory requires manual review; no files changed.')
    mod.mkdir(exist_ok=True)
    lock = acquire_install_lock(user_data)
    transaction = None
    moved = []
    target = mod / 'CADWiz'
    activated = False
    try:
        previous = candidates(mod)
        backup_root = user_data / 'CADWiz-backups'
        if linked(backup_root):
            raise ValueError('Linked backup directory requires manual review.')
        backup_root.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-')
        transaction = Path(tempfile.mkdtemp(prefix=stamp, dir=backup_root))
        stage = transaction / 'staged'
        expected = {}
        for path in payload_files(source):
            relative = path.relative_to(source)
            (stage / relative).parent.mkdir(parents=True, exist_ok=True)
            expected[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
            shutil.copy2(path, stage / relative)
        validate(stage)
        if hashes(stage) != expected:
            raise ValueError('Staged files do not match the source; active installation was not changed.')
        records = []
        for number, old in enumerate(previous):
            saved = transaction / f'previous-{number}'
            record = {'original': str(old), 'backup': str(saved), 'hashes': hashes(old)}
            records.append(record)
        manifest = {'schema_version': 1, 'target': str(target), 'previous': records, 'state': 'staged'}
        manifest_path = transaction / 'rollback.json'
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        for record in records:
            old, saved = Path(record['original']), Path(record['backup'])
            old.rename(saved)
            moved.append((old, saved))
        stage.rename(target)
        activated = True
        validate(target)
        if hashes(target) != expected:
            raise ValueError('Post-install file integrity check failed.')
        for record in records:
            if hashes(Path(record['backup'])) != record['hashes']:
                raise ValueError('Backup integrity check failed.')
        if candidates(mod) != [target]:
            raise ValueError('Installation reconciliation did not leave one CADWiz directory.')
        manifest['state'] = 'files_verified'
        manifest['installed_hashes'] = expected
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        return {'files_verified': True, 'startup_verified': False, 'target': str(target),
                'rollback_manifest': str(manifest_path), 'previous_installations': len(moved),
                'message': 'Files and backups verified. Restart FreeCAD and select CADWiz to verify workbench and panel. AI setup is separate.'}
    except BaseException:
        if activated:
            target.rename(transaction / 'failed-new-install')
        for old, saved in reversed(moved):
            saved.rename(old)
        raise
    finally:
        release_install_lock(user_data, lock)


def rollback(manifest_path: Path) -> dict:
    manifest_path = manifest_path.resolve(strict=True)
    transaction = manifest_path.parent
    user_data = transaction.parent.parent
    if transaction.parent.name != 'CADWiz-backups':
        raise ValueError('Not a CADWiz rollback manifest.')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    target = user_data / 'Mod/CADWiz'
    if manifest.get('target') != str(target) or manifest.get('state') != 'files_verified':
        raise ValueError('Rollback state or target is invalid.')
    # Validate every path and hash before moving anything. Preserve changed files.
    if not target.is_dir() or target.is_symlink() or hashes(target) != manifest['installed_hashes']:
        raise ValueError('Installed files changed; automatic rollback refused. All files preserved.')
    for number, record in enumerate(manifest['previous']):
        old, saved = Path(record['original']), Path(record['backup'])
        if old.parent != target.parent or saved != transaction / f'previous-{number}' or linked(saved):
            raise ValueError('Unsafe rollback paths.')
        kind = candidate_kind(old.name)
        if kind is None or (kind == 'versioned' and not versioned_identity(saved)):
            raise ValueError('Rollback may only restore CADWiz installation folders.')
        # macOS uses PosixPath even on case-insensitive APFS: unequal strings
        # can identify the same directory. WindowsPath equality hid this bug.
        occupied = old.exists() and not old.samefile(target)
        if occupied or hashes(saved) != record['hashes']:
            raise ValueError('A backup or destination changed; all files preserved.')
    lock = acquire_install_lock(user_data)
    restored = []
    new = transaction / 'rolled-back-install'
    try:
        target.rename(new)
        try:
            for record in manifest['previous']:
                old, saved = Path(record['original']), Path(record['backup'])
                saved.rename(old)
                restored.append((old, saved))
        except BaseException:
            for old, saved in reversed(restored):
                old.rename(saved)
            new.rename(target)
            raise
        manifest['state'] = 'rolled_back'
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        return {'rolled_back': True, 'startup_verified': False, 'preserved_new_install': str(new)}
    finally:
        release_install_lock(user_data, lock)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument('--user-data', type=Path)
    parser.add_argument('--rollback', type=Path)
    args = parser.parse_args()
    try:
        import FreeCAD
        version = tuple(int(v) for v in FreeCAD.Version()[:2])
        if version < (1, 1):
            raise ValueError('FreeCAD 1.1 or newer is required.')
        data = Path(FreeCAD.getUserAppDataDir())
        if args.user_data and args.user_data.resolve() != data.resolve():
            raise ValueError('Requested user directory differs from the selected FreeCAD runtime.')
        if sys.platform != 'win32':
            running = subprocess.run(['pgrep', '-ix', 'freecad'], capture_output=True)
            if running.returncode == 0:
                raise ValueError('Save your work and quit FreeCAD completely before installation or rollback.')
            if running.returncode != 1:
                raise ValueError('Could not check whether FreeCAD is running; no installation attempted.')
        result = rollback(args.rollback) if args.rollback else install(args.source, data)
        print(json.dumps(result, indent=2))
        return 0
    except Exception as error:
        print(f'CADWiz installation stopped: {type(error).__name__}: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
