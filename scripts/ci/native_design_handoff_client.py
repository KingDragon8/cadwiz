# SPDX-License-Identifier: LGPL-2.1-or-later
"""Real packaged MCP client for the disposable GUI acceptance fixture.

No model service, account enrollment or assistant impersonation is involved.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import traceback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--python', required=True)
    parser.add_argument('--document', required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    def phase(value):
        (args.output / 'client-phase.json').write_text(json.dumps({'phase': value}), encoding='utf-8')
    def unpack(result):
        assert not result.isError, result
        return json.loads(next(c.text for c in result.content if c.type == 'text'))
    async def run():
        env = dict(os.environ, CADWIZ_CLIENT_APP='codex_cli')
        launcher = args.root / 'freecad/CADWiz/integrations/cadwiz_plugin/offline_launcher.py'
        async with stdio_client(StdioServerParameters(command=args.python, args=[str(launcher)], env=env)) as (read, write):
            async with ClientSession(read, write) as client:
                await client.initialize()
                posted = unpack(await client.call_tool('show_concepts', {'cards': [
                    {'title': 'Keep the fixture at 40 mm', 'svg': '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect x="10" y="10" width="100" height="60" fill="blue"/></svg>'},
                    {'title': 'Widen the fixture to 45 mm', 'svg': '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect x="10" y="10" width="130" height="60" fill="green"/></svg>'}]}))
                scope = {k: posted[k] for k in ['project_id', 'round_token']}
                phase('waiting_selection')
                selected = unpack(await client.call_tool('wait_for_design_action', {**scope, 'timeout_seconds': 30}))
                assert selected.get('action', {}).get('kind') == 'selection' and selected['action']['card'] == 2, selected
                phase('waiting_build')
                requested = unpack(await client.call_tool('wait_for_design_action', {**scope, 'timeout_seconds': 30}))
                assert requested.get('action', {}).get('kind') == 'make_3d', requested
                phase('building')
                built = unpack(await client.call_tool('build_model', {'document': args.document,
                    'code': "doc.Params.set('A1', '45 mm')\ndoc.recompute()", 'note': 'Disposable native button handoff fixture',
                    'design_action_id': requested['action']['id']}))
                assert built.get('ok'), built
                replay = unpack(await client.call_tool('build_model', {'document': args.document,
                    'code': "doc.Params.set('A1', '50 mm')\ndoc.recompute()", 'design_action_id': requested['action']['id']}))
                assert replay.get('ok') is False, replay
                return {'status': 'PASS', 'selection': selected, 'build_request': requested, 'build_result': built,
                        'replay_rejected': True, 'consumer': 'real packaged MCP test client; not a live Claude/Codex model session'}
    try:
        result = asyncio.run(asyncio.wait_for(run(), 180))
    except Exception:
        result = {'status': 'FAIL', 'error': traceback.format_exc()}
    (args.output / 'client-result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
