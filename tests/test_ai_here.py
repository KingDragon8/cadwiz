# SPDX-License-Identifier: LGPL-2.1-or-later
import pytest

from freecad.CADWiz.integrations.cadwiz_plugin import ai_here


@pytest.mark.parametrize("found, order, words", [
    ({"claude": "here", "chatgpt": "open"}, ["chatgpt", "claude"], "Codex is open"),
    ({"claude": "open", "chatgpt": "here"}, ["claude", "chatgpt"], "Claude is open"),
    ({"claude": "open", "chatgpt": "open"}, ["claude", "chatgpt"], "both open"),
    ({"chatgpt": "here"}, ["chatgpt"], "You have Codex"),
])
def test_the_open_app_comes_first(found, order, words):
    assert ai_here.in_order(found) == order and words in ai_here.sentence(found)


def test_looking_works_on_this_computer():
    assert set(ai_here.look()) <= {"claude", "chatgpt"}
