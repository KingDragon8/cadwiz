from types import SimpleNamespace as NS
import pytest
from CADWiz.integrations.cadwiz_plugin.learning import LearningPanel,STYLES
from CADWiz.integrations.cadwiz_plugin.slim_panel import _Panel as SlimPanel


def learning_fixture(shared=True,clipboard_error=False):
    lesson=LearningPanel.__new__(LearningPanel)
    copied=[];shared_requests=[]
    def copy(value):
        if clipboard_error:raise RuntimeError('clipboard unavailable')
        copied.append(value)
    def freeze(*,request):
        shared_requests.append(request)
        if isinstance(shared,Exception):raise shared
        return shared
    lesson.panel=NS(freeze_for_claude=freeze,QtWidgets=NS(QApplication=NS(clipboard=lambda:NS(setText=copy))))
    lesson.topic=NS(currentText=lambda:'Round an edge')
    lesson.preview=NS(text='',setPlainText=lambda text:setattr(lesson.preview,'text',text))
    lesson.status=NS(text='',setText=lambda text:setattr(lesson.status,'text',text))
    lesson.descriptions={name:name for name in STYLES}
    lesson.description=NS(setText=lambda _:None)
    lesson.mode_buttons={}
    for name in STYLES:
        button=NS(checked=False)
        button.setChecked=lambda value,b=button:setattr(b,'checked',value)
        lesson.mode_buttons[name]=button
    return lesson,copied,shared_requests


@pytest.mark.parametrize('style',list(STYLES))
def test_choice_visibly_prepares_the_exact_lesson_and_explains_how_to_start(style):
    lesson,copied,shared=learning_fixture()
    lesson.request(style)
    assert style in lesson.preview.text and 'Round an edge' in lesson.preview.text
    assert copied==[lesson.preview.text]
    assert shared[0]['learning_style']==style
    assert 'Paste it into your AI assistant and press Send' in lesson.status.text
    assert all(button.checked==(name==style) for name,button in lesson.mode_buttons.items())


def test_failed_view_share_keeps_the_request_usable_and_does_not_claim_delivery():
    lesson,copied,_=learning_fixture(shared=RuntimeError('no view'))
    lesson.request('Guide me')
    assert copied and lesson.preview.text
    assert 'could not be confirmed' in lesson.status.text
    assert 'inspect the current model' in lesson.status.text
    assert 'are shared' not in lesson.status.text


def test_failed_clipboard_still_shows_a_copyable_request_and_clear_recovery():
    lesson,copied,shared=learning_fixture(clipboard_error=True)
    lesson.request('Explain this')
    assert lesson.preview.text and not copied and not shared
    assert 'Clipboard unavailable' in lesson.status.text
    assert 'Copy the lesson request' in lesson.status.text


def test_learn_activation_sets_selected_state_even_on_a_legacy_noncheckable_button():
    button=NS(checked=False,checkable=False)
    button.setCheckable=lambda value:setattr(button,'checkable',value)
    button.setChecked=lambda value:setattr(button,'checked',value)
    dialog=NS(show=lambda:None,raise_=lambda:None,activateWindow=lambda:None)
    panel=NS(stop_animation=lambda:None,learn_button=button,learning=NS(dialog=dialog))
    SlimPanel.show_learning(panel)
    assert button.checkable and button.checked
