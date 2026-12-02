# SPDX-License-Identifier: LGPL-2.1-or-later
"""Button-to-active-tool handoff, scope protection and durable at-most-once receipt."""
import asyncio
import json
import threading
from types import SimpleNamespace

import pytest

from ai_freecad_core.cadwiz_screen.concepts import ConceptCard, ConceptHistory
from integrations.cadwiz_plugin.design_handoff import wait_for_action
from integrations.cadwiz_plugin.session import PluginSession
from integrations.cadwiz_plugin import server


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path / 'local'))
    monkeypatch.setenv('CADWIZ_SETTINGS_FILE', str(tmp_path / 'settings.json'))
    doc = SimpleNamespace(Name='Tray', Label='Tray', FileName=str(tmp_path / 'Tray.FCStd'), Objects=[])
    app = SimpleNamespace(ActiveDocument=doc, listDocuments=lambda: {doc.Name: doc})
    s = PluginSession(app=app, project_root=tmp_path / 'projects', log_path=tmp_path / 'calls.jsonl')
    s.screen.concepts.add_round([ConceptCard('First', 'first.svg', 'sketch'), ConceptCard('Second', 'second.svg', 'sketch')])
    s.screen.save_concepts()
    return s


def waiter(session):
    snap = session.call('concept_choice')
    return snap, lambda tool, args, seconds: session.call(tool, args)


def test_selection_reaches_active_mcp_tool_then_build_button_without_repeated_chat(session, monkeypatch):
    snap, invoke = waiter(session)
    picked = False
    def gui_call(tool, args, **kwargs):
        nonlocal picked
        result = invoke(tool, args, 5)
        if tool == 'concept_choice' and not picked:
            # Native Qt serializes clicks and bridge calls on its GUI thread.
            # Place the click between reads, rather than racing a session reload
            # against a Timer mutating that same in-memory fixture.
            session.screen.concepts.pick(1, 2)
            session.screen.save_concepts()
            picked = True
        return result
    monkeypatch.setattr(server, 'call', gui_call)
    host = server.build_server()
    result = asyncio.run(host.call_tool('wait_for_design_action', {
        'project_id': snap['project_id'], 'round_token': snap['round_token'], 'timeout_seconds': 2}))
    result = json.loads(result[0].text)
    assert result['status'] == 'received'
    assert result['action']['kind'] == 'selection' and result['action']['card'] == 2
    assert result['action']['title'] == 'Second' and result['build_started'] is False
    assert result['acknowledgement'] == 'connector_received'
    # A new explicit button action, rather than selecting a card, requests 3D.
    session.screen.concepts.request_3d()
    session.screen.save_concepts()
    build = wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)
    assert build['action']['kind'] == 'make_3d' and build['action']['card'] == 2
    assert build['build_started'] is False and build['operation_replayed'] is False
    assert 'build_model' not in session.log_path.read_text()


def test_receipt_survives_reopen_and_double_click_does_not_enqueue_again(session):
    session.screen.concepts.pick(1, 1)
    session.screen.concepts.request_3d()
    snap, invoke = waiter(session)
    result = wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)
    ident = result['action']['id']
    session.screen.concepts = ConceptHistory.from_dict(json.loads(session.screen.concepts_file.read_text()))
    session.screen.concepts.request_3d()
    assert session.screen.concepts.pending_action['id'] == ident
    assert session.screen.concepts.claimed_action == ident
    assert wait_for_action(invoke, snap['project_id'], snap['round_token'], .01)['status'] == 'waiting'
    assert session.call('claim_design_action', {**{k: snap[k] for k in ['project_id', 'round_token']}, 'action_id': ident})['status'] == 'already_received'


def test_changed_project_or_round_cannot_deliver_a_stale_choice(session):
    snap, invoke = waiter(session)
    session.screen.concepts.pick(1, 1)
    session.screen.concepts.add_round([ConceptCard('New', 'new.svg', 'sketch')])
    assert wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)['status'] == 'context_changed'
    assert session.screen.concepts.pending_action is None
    snap, invoke = waiter(session)
    session.app.ActiveDocument = SimpleNamespace(Name='Different', FileName='', Objects=[])
    assert wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)['status'] == 'context_changed'


def test_selection_race_before_claim_is_rejected(session):
    session.screen.concepts.pick(1, 1)
    snap, invoke = waiter(session)
    def racing(tool, args, seconds):
        if tool == 'claim_design_action':
            session.screen.concepts.pick(1, 2)
        return invoke(tool, args, seconds)
    assert wait_for_action(racing, snap['project_id'], snap['round_token'], 1)['status'] == 'selection_changed'
    assert not session.screen.concepts.claimed_action


def test_failed_receipt_save_never_reports_delivery_or_claims_success(session, monkeypatch):
    session.screen.concepts.pick(1, 1)
    snap, invoke = waiter(session)
    def fail(**kwargs):
        raise OSError('disk full')
    monkeypatch.setattr(session.screen, 'save_concepts', fail)
    result = wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)
    assert result['ok'] is False and result['build_started'] is False
    assert not session.screen.concepts.claimed_action


def test_connection_loss_is_not_retried_or_converted_to_build_permission():
    calls = []
    def disconnected(*args):
        calls.append(args)
        return {'ok': False, 'error_code': 'CW-CONNECTION-LOST'}
    result = wait_for_action(disconnected, 'a' * 64, 'b' * 64, 1)
    assert len(calls) == 1 and result['error_code'] == 'CW-CONNECTION-LOST'
    assert result['operation_replayed'] is False and result['build_started'] is False


@pytest.mark.parametrize('timeout', [0, -1, 121, float('nan'), float('inf'), True])
def test_wait_is_bounded_and_bad_timeout_cannot_poll(timeout):
    with pytest.raises(ValueError):
        wait_for_action(lambda *args: pytest.fail('Invalid wait reached bridge'), 'a' * 64, 'b' * 64, timeout)


def test_atomic_save_failure_preserves_previous_history(session, monkeypatch):
    before = session.screen.concepts_file.read_bytes()
    session.screen.concepts.pick(1, 2)
    from integrations.cadwiz_plugin import screen
    monkeypatch.setattr(screen.os, 'replace', lambda *args: (_ for _ in ()).throw(OSError('locked')))
    with pytest.raises(OSError):
        session.screen.save_concepts(strict=True)
    assert session.screen.concepts_file.read_bytes() == before


def test_one_use_build_token_rejects_replay_without_touching_geometry(session):
    session.screen.concepts.pick(1, 1)
    session.screen.concepts.request_3d()
    snap, invoke = waiter(session)
    result = wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)
    ident = result['action']['id']
    session._consume_design_action(ident)
    assert session.screen.concepts.started_action == ident
    from integrations.cadwiz_plugin.session import PlainError
    with pytest.raises(PlainError):
        session._consume_design_action(ident)
    reopened = ConceptHistory.from_dict(json.loads(session.screen.concepts_file.read_text()))
    assert reopened.started_action == ident
    assert session.app.ActiveDocument.Objects == []


def test_changed_selection_after_receipt_cannot_start_the_old_build(session):
    session.screen.concepts.pick(1, 1)
    session.screen.concepts.request_3d()
    snap, invoke = waiter(session)
    ident = wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)['action']['id']
    session.screen.concepts.pick(1, 2)
    from integrations.cadwiz_plugin.session import PlainError
    with pytest.raises(PlainError, match='selected design changed'):
        session._consume_design_action(ident)
    assert not session.screen.concepts.started_action


def test_selection_only_receipt_never_creates_a_build_token(session):
    session.screen.concepts.pick(1, 1)
    snap, invoke = waiter(session)
    ident = wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)['action']['id']
    from integrations.cadwiz_plugin.session import PlainError
    with pytest.raises(PlainError):
        session._consume_design_action(ident)


def test_failed_build_token_save_cannot_consume_or_start_the_request(session, monkeypatch):
    session.screen.concepts.pick(1, 1)
    session.screen.concepts.request_3d()
    snap, invoke = waiter(session)
    ident = wait_for_action(invoke, snap['project_id'], snap['round_token'], 1)['action']['id']
    def fail(**kwargs):
        raise OSError('real write failed')
    monkeypatch.setattr(session.screen, 'save_concepts', fail)
    with pytest.raises(OSError):
        session._consume_design_action(ident)
    assert not session.screen.concepts.started_action


def test_cancelled_request_cannot_claim_an_action_after_its_snapshot(session):
    session.screen.concepts.pick(1, 1)
    snap, invoke = waiter(session)
    stopped = threading.Event()
    calls = []
    def cancel_after_read(tool, args, seconds):
        calls.append(tool)
        result = invoke(tool, args, seconds)
        stopped.set()
        return result
    result = wait_for_action(cancel_after_read, snap['project_id'], snap['round_token'], 1, cancelled=stopped.is_set)
    assert result['status'] == 'cancelled' and calls == ['concept_choice']
    assert not session.screen.concepts.claimed_action


def test_mcp_cancellation_stops_background_polling(session, monkeypatch):
    snap, invoke = waiter(session)
    calls = []
    def observed(tool, args, **kwargs):
        calls.append(tool)
        return invoke(tool, args, 5)
    monkeypatch.setattr(server, 'call', observed)
    host = server.build_server()
    async def run():
        pending = asyncio.create_task(host.call_tool('wait_for_design_action', {
            'project_id': snap['project_id'], 'round_token': snap['round_token'], 'timeout_seconds': 30}))
        for _ in range(100):
            if calls:
                break
            await asyncio.sleep(.01)
        assert calls, 'Exercise cancellation after polling actually started'
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        await asyncio.sleep(.7)
        count = len(calls)
        await asyncio.sleep(.7)
        assert count == len(calls) and 'claim_design_action' not in calls
    asyncio.run(run())
