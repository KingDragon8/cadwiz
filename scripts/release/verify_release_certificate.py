"""Fail closed unless exact release files have complete download-suite evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re

SCENARIOS = (
    'browser_download_security_enabled', 'integrity_version_links',
    'clean_install_first_use', 'supported_upgrades', 'modified_owned_files',
    'download_network_cache_failures', 'disk_permissions_real_locks',
    'termination_reboot_recovery', 'uninstall_reinstall_data_preserved',
    'restart_core_functionality',
)


def checked_file(root, item):
    relative = Path(item['path'])
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Evidence/artifact paths must stay inside the certificate folder')
    path = root / relative
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError('Missing or unsafe file: ' + str(relative))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != item.get('sha256'):
        raise ValueError('File hash mismatch: ' + str(relative))
    return digest


def validate(path):
    root = path.resolve().parent
    data = json.loads(path.read_text(encoding='utf8'))
    if data.get('schema') != 1 or not data.get('product') or not data.get('version'):
        raise ValueError('Missing product, version or certificate schema')
    if not re.fullmatch(r'[a-f0-9]{40}', data.get('source_commit', '')):
        raise ValueError('A full source commit is required')
    environments = data.get('advertised_environments', [])
    if (not environments or any(not isinstance(e, str) or not e for e in environments)
            or len(set(environments)) != len(environments)):
        raise ValueError('Complete, unique advertised environment matrix required')
    artifacts = data.get('artifacts', [])
    if not artifacts:
        raise ValueError('No final release artifacts')
    coverage = set()
    for artifact in artifacts:
        checked_file(root, artifact)
        targets = artifact.get('environments', [])
        if not targets or not set(targets).issubset(environments):
            raise ValueError('Artifact target environments missing or unknown')
        coverage.update(targets)
    if coverage != set(environments):
        raise ValueError('Advertised environments lack release artifacts')
    cases = {}
    for case in data.get('cases', []):
        key = (case['environment'], case['scenario'])
        if key in cases or key[0] not in environments or key[1] not in SCENARIOS:
            raise ValueError('Duplicate or unknown test case: ' + str(key))
        if case.get('status') != 'PASS' or not case.get('evidence'):
            raise ValueError('Not passed or missing evidence: ' + str(key))
        for evidence in case['evidence']:
            checked_file(root, evidence)
        cases[key] = case
    required = {(e, s) for e in environments for s in SCENARIOS}
    if set(cases) != required:
        raise ValueError('Required scenarios missing: ' + str(sorted(required - set(cases))))
    return {'product': data['product'], 'version': data['version'],
            'source_commit': data['source_commit'], 'certified_artifacts': artifacts,
            'certificate_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'passed_cases': len(cases)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('certificate', type=Path)
    args = parser.parse_args()
    try:
        result = validate(args.certificate)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('PUBLICATION BLOCKED: ' + str(error))
        return 1
    print('INTERNAL RELEASE CERTIFICATION PASSED')
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
