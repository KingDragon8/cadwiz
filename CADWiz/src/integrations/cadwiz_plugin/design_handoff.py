# SPDX-License-Identifier: LGPL-2.1-or-later
"""Bounded client-request wait; no unsolicited sampling or hidden AI calls.

The GUI atomically claims a pending button action before it is returned. Lost
responses are deliberately not replayed. A claim means connector receipt, never
model execution, assistant acknowledgement, or geometric verification.
"""
import hashlib
import json
import math
import time


def context(screen, pid):
    project = hashlib.sha256((str(pid) + ':' + str(screen.concepts_file.resolve())).encode()).hexdigest()
    current = screen.concepts.current
    identity = {'round': current.number, 'utc': current.utc,
                'cards': [(c.title, c.picture) for c in current.cards]} if current else None
    token = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    return {'project_id': project, 'round_token': token}


def wait_for_action(invoke, project_id, round_token, timeout_seconds=90, *, clock=time.monotonic, sleep=time.sleep, cancelled=lambda: False):
    if not isinstance(project_id, str) or len(project_id) != 64 or not isinstance(round_token, str) or len(round_token) != 64:
        raise ValueError('Use project_id and round_token from show_concepts or concept_choice.')
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 120:
        raise ValueError('timeout_seconds must be greater than zero and at most 120.')
    expected = {'project_id': project_id, 'round_token': round_token}
    deadline = clock() + timeout_seconds
    while clock() < deadline:
        if cancelled():
            return {'ok': True, 'status': 'cancelled', 'build_started': False}
        snapshot = invoke('concept_choice', {}, min(5, max(.05, deadline - clock())))
        if not snapshot.get('ok'):
            return {**snapshot, 'operation_replayed': False, 'build_started': False}
        if any(snapshot.get(k) != v for k, v in expected.items()):
            return {'ok': True, 'status': 'context_changed', 'build_started': False,
                    'guidance': 'The project, FreeCAD process or concept round changed. Inspect it before continuing.'}
        action = snapshot.get('pending_action')
        if isinstance(action, dict) and action.get('id') != snapshot.get('claimed_action'):
            if cancelled():
                return {'ok': True, 'status': 'cancelled', 'build_started': False}
            result = invoke('claim_design_action', {**expected, 'action_id': action['id']}, min(5, max(.05, deadline - clock())))
            if result.get('status') == 'received':
                return {**result, 'build_started': False, 'operation_replayed': False,
                        'next_step': 'Acknowledge the numbered choice in this conversation. Build only for kind=make_3d; bind the intended document and call build_model with design_action_id=action.id. The one-use ID rejects changed selections and replay. Verify the result normally. Selection alone is not build permission.'}
            return {**result, 'build_started': False, 'operation_replayed': False}
        sleep(min(.5, max(0, deadline - clock())))
    return {'ok': True, 'status': 'waiting', **expected, 'build_started': False,
            'guidance': 'No new button action arrived in this bounded wait. The selection is saved; do not invent acknowledgement or start a build. The user can continue in chat or you can wait again.'}
