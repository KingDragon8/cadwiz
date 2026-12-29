import zipfile
from CADWiz.integrations.ai_master.execution_budget import seconds_for, saved_pattern_instances


def fixture(tmp_path, text):
    path=tmp_path/'model.FCStd'
    with zipfile.ZipFile(path,'w') as z:z.writestr('Document.xml',text)
    return path


def test_patterns_receive_more_than_the_simple_edit_budget(tmp_path):
    path=fixture(tmp_path,'<Document><Property name="Occurrences"><Integer value="303"/></Property><Property name="Occurrences"><Integer value="303"/></Property></Document>')
    assert saved_pattern_instances(path)==606
    assert 500 < seconds_for({'source_path':str(path)}) <= 600
    assert 500 < seconds_for({'action':'export','native_path':str(path)}) <= 600
    assert seconds_for({})==60


def test_no_progress_or_large_pattern_can_remove_the_hard_ceiling(tmp_path):
    path=fixture(tmp_path,'<Document><Property name="Occurrences"><Integer value="999999999"/></Property></Document>')
    assert seconds_for({'source_path':str(path)})==600
    assert seconds_for({'time_limit_s':999999})==600
    assert seconds_for({'time_limit_s':.1})==1


def test_corrupt_or_entity_bearing_file_gets_safe_default(tmp_path):
    assert seconds_for({'source_path':str(fixture(tmp_path,'not xml'))})==60
    assert seconds_for({'source_path':str(fixture(tmp_path,'<!DOCTYPE X><Document/>'))})==60


def test_requested_pattern_growth_is_budgeted_without_executing_model_code():
    request={'script':'doc.first.Occurrences=303\ndoc.second.Occurrences=303\nraise RuntimeError("never execute during analysis")'}
    assert 500 < seconds_for(request) <= 600
