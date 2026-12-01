from pathlib import Path
import importlib.util
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts/release'))
spec=importlib.util.spec_from_file_location('publish_cadwiz',ROOT/'scripts/release/publish_release.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def test_invalid_certificate_cannot_even_contact_github(tmp_path,monkeypatch):
    calls=[]
    monkeypatch.setattr(module.subprocess,'run',lambda *args,**kwargs:calls.append(args))
    monkeypatch.setattr(module.subprocess,'check_output',lambda *args,**kwargs:calls.append(args))
    path=tmp_path/'certificate.json';path.write_text('{"schema":1,"product":"CADWiz","version":"0.9.6"}')
    with pytest.raises(ValueError):module.publish(path,execute=True)
    assert calls==[]


@pytest.mark.parametrize("stable", [False, True])
def test_release_kind_is_explicit_and_does_not_bypass_certificate(tmp_path,monkeypatch,stable):
    calls=[]
    monkeypatch.setattr(module.subprocess,'run',lambda *a,**kw:calls.append(a))
    monkeypatch.setattr(module.subprocess,'check_output',lambda *a,**kw:calls.append(a))
    path=tmp_path/'certificate.json';path.write_text('{"schema":1}')
    with pytest.raises(ValueError):module.publish(path,execute=True,stable=stable)
    assert calls==[]


@pytest.mark.parametrize("stable", [False, True])
def test_release_plan_records_requested_kind(tmp_path,monkeypatch,stable):
    monkeypatch.setattr(module,'validate',lambda path:{'product':'CADWiz','version':'1.0.0','source_commit':'a'*40,'certified_artifacts':[{'path':name} for name in ['cadwiz-1.0.0.zip','CADWiz-Setup-1.0.0.exe','CADWiz.mcpb']]})
    assert module.publish(tmp_path/'certificate.json',stable=stable)['prerelease'] is (not stable)
