from types import SimpleNamespace

from CADWiz.ai_freecad_core.cadwiz_screen.concepts import ConceptCard
from CADWiz.integrations.cadwiz_plugin.screen import ProjectScreens


def add_design(screen, title):
    screen.concepts.add_round([ConceptCard(title=title, picture='', kind='sketch')])
    screen.save_concepts()


def test_project_isolation_and_restart(tmp_path):
    a = SimpleNamespace(Name='Model', FileName=str(tmp_path / 'a.FCStd'))
    b = SimpleNamespace(Name='Model', FileName=str(tmp_path / 'b.FCStd'))
    screens = ProjectScreens(tmp_path)
    add_design(screens.for_document(a), 'A')
    assert not screens.for_document(b).concepts.rounds
    add_design(screens.for_document(b), 'B')
    assert screens.for_document(a).concepts.rounds[0].cards[0].title == 'A'
    restarted = ProjectScreens(tmp_path)
    assert restarted.for_document(a).concepts.rounds[0].cards[0].title == 'A'
    assert restarted.for_document(b).concepts.rounds[0].cards[0].title == 'B'
    assert not restarted.for_document(None).concepts.rounds


def test_first_save_retains_unsaved_designs_and_same_name_is_not_identity(tmp_path):
    screens = ProjectScreens(tmp_path)
    a = SimpleNamespace(Name='Unnamed', FileName='')
    b = SimpleNamespace(Name='Unnamed', FileName='')
    add_design(screens.for_document(a), 'Unsaved A')
    assert not screens.for_document(b).concepts.rounds
    a.FileName = str(tmp_path / 'saved.FCStd')
    assert screens.for_document(a).concepts.rounds[0].cards[0].title == 'Unsaved A'
    assert ProjectScreens(tmp_path).for_document(a).concepts.rounds[0].cards[0].title == 'Unsaved A'


def test_unattributed_legacy_history_is_preserved_not_imported(tmp_path):
    legacy = tmp_path / 'concepts' / 'history.json'
    legacy.parent.mkdir()
    legacy.write_text('{"legacy": true}')
    screens = ProjectScreens(tmp_path)
    assert not screens.for_document(SimpleNamespace(Name='A', FileName=str(tmp_path / 'a.FCStd'))).concepts.rounds
    assert legacy.read_text() == '{"legacy": true}'


def test_frozen_communication_is_isolated_and_restored(tmp_path):
    screens = ProjectScreens(tmp_path)
    a = SimpleNamespace(Name='A', FileName=str(tmp_path / 'a.FCStd'))
    b = SimpleNamespace(Name='B', FileName=str(tmp_path / 'b.FCStd'))
    screens.for_document(a).freeze(picture='', clean_picture='', camera=None, aspect=1,
                                   selection=[], view='front', cut_away=False,
                                   document='A', file=a.FileName, version=1, latest_version=1)
    assert screens.for_document(b).read() is None
    assert screens.for_document(a).read()['document'] == 'A'
    restarted = ProjectScreens(tmp_path)
    assert restarted.for_document(a).read()['document'] == 'A'
    assert restarted.for_document(b).read() is None


def test_pre_model_draft_follows_new_unsaved_model_only(tmp_path):
    screens = ProjectScreens(tmp_path)
    add_design(screens.for_document(None), 'New concept')
    existing = SimpleNamespace(Name='Existing', FileName=str(tmp_path / 'existing.FCStd'))
    assert not screens.for_document(existing).concepts.rounds
    new = SimpleNamespace(Name='New', FileName='')
    assert screens.for_document(new).concepts.rounds[0].cards[0].title == 'New concept'
    assert not screens.for_document(None).concepts.rounds
