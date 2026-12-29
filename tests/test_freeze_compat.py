import pytest
from CADWiz.integrations.cadwiz_plugin.freeze_compat import freeze_frame


def test_legacy_session_keeps_references_on_shared_frame():
    class Legacy:
        def freeze(self, *, picture):
            self.shown = {'picture': picture, 'marks': [{'number': 3}]}
            return dict(self.shown)

        def _write(self):
            self.persisted = dict(self.shown)

    screen = Legacy()
    refs = [{'mark': 3, 'object': 'CableTray'}]
    result = freeze_frame(screen, picture='frame.png', geometry_references=refs)
    assert result == screen.persisted == screen.shown
    assert result['geometry_references'] == refs
    assert result['marks'] == [{'number': 3}]


def test_modern_internal_error_is_not_retried():
    class Modern:
        calls = 0

        def freeze(self, *, geometry_references, picture):
            self.calls += 1
            assert geometry_references == [{'mark': 1}]
            raise TypeError('internal failure')

    screen = Modern()
    with pytest.raises(TypeError, match='internal failure'):
        freeze_frame(screen, geometry_references=[{'mark': 1}], picture='frame.png')
    assert screen.calls == 1
