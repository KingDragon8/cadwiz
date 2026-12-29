"""What every test shares.

No test may call a paid AI service (founder ruling, 2026-10-06).
The AI connection is off until a user turns it on; tests of what happens once it is
on start from "on". `test_ai_connection_is_the_users_choice.py` tests the real default.
"""
import pytest

from CADWiz.ai_freecad_core.ai.spend_guard import install_egress_guard

install_egress_guard()


@pytest.fixture(autouse=True)
def the_user_turned_the_ai_connection_on(monkeypatch):
    from CADWiz.integrations.cadwiz_plugin import runtime_control

    monkeypatch.setattr(runtime_control, "DEFAULT", {"enabled": True, "assistant_access": True})
