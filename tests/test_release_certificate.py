"""Synthetic certificates exercise the gate, not actual release qualification."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('release_certificate', ROOT / 'scripts/release/verify_release_certificate.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


@pytest.fixture
def certificate(tmp_path):
    (tmp_path / 'app.zip').write_bytes(b'fixture package, not real software')
    (tmp_path / 'test-evidence.json').write_text('{"fixture":true}', encoding='utf8')
    def item(name):
        return {'path': name, 'sha256': hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()}
    data = {'schema': 1, 'product': 'TEST FIXTURE', 'version': '0.0.0', 'source_commit': 'a' * 40,
            'advertised_environments': ['fixture-os-browser'],
            'artifacts': [dict(item('app.zip'), environments=['fixture-os-browser'])],
            'cases': [{'environment': 'fixture-os-browser', 'scenario': s, 'status': 'PASS',
                       'evidence': [item('test-evidence.json')]} for s in gate.SCENARIOS]}
    path = tmp_path / 'certificate.json'
    return path, data


def save(pair):
    path, data = pair
    path.write_text(json.dumps(data), encoding='utf8')
    return path


def test_complete_fixture_passes_and_binds_manifest(certificate):
    path = save(certificate)
    result = gate.validate(path)
    assert result['passed_cases'] == len(gate.SCENARIOS)
    assert result['certificate_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize('status', ['FAIL', 'SKIPPED', 'NOT TESTED'])
def test_nonpassing_status_blocks(certificate, status):
    certificate[1]['cases'][0]['status'] = status
    with pytest.raises(ValueError, match='Not passed'): gate.validate(save(certificate))


@pytest.mark.parametrize('missing', ['scenario', 'evidence', 'environment_coverage', 'source_commit'])
def test_missing_required_qualification_blocks(certificate, missing):
    data = certificate[1]
    if missing == 'scenario': data['cases'].pop()
    elif missing == 'evidence': data['cases'][0]['evidence'] = []
    elif missing == 'environment_coverage': data['advertised_environments'].append('another-os')
    else: data.pop('source_commit')
    with pytest.raises(ValueError): gate.validate(save(certificate))


@pytest.mark.parametrize('changed', ['app.zip', 'test-evidence.json'])
def test_changed_bytes_invalidate_certification(certificate, changed):
    path = save(certificate)
    (path.parent / changed).write_bytes(b'changed after testing')
    with pytest.raises(ValueError, match='hash mismatch'): gate.validate(path)


def test_path_escape_blocks(certificate):
    certificate[1]['artifacts'][0]['path'] = '../outside.zip'
    with pytest.raises(ValueError, match='inside'): gate.validate(save(certificate))


def test_duplicate_case_cannot_replace_missing_coverage(certificate):
    data = certificate[1]
    data['cases'][-1] = data['cases'][0]
    with pytest.raises(ValueError, match='Duplicate'): gate.validate(save(certificate))
