"""Persistent local enable/disconnect states, independent of third-party MCP settings."""
import json

#: Before the user has chosen: CADWiz works, and no AI app can reach it.
DEFAULT = {'enabled': True, 'assistant_access': False}


def state_path():
    from integrations.cadwiz_plugin.session import plugin_data_dir
    return plugin_data_dir() / 'runtime-control.json'


def load():
    path = state_path()
    if not path.exists():
        return dict(DEFAULT)
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        if value.get('schema') != 1 or type(value.get('enabled')) is not bool or type(value.get('assistant_access')) is not bool:
            raise ValueError('Invalid runtime-control state')
        return {'enabled': value['enabled'], 'assistant_access': value['assistant_access']}
    except (OSError, ValueError, AttributeError):
        return {'enabled': False, 'assistant_access': False, 'error': 'Runtime controls need repair; saved file was preserved.'}


def set_state(*, enabled=None, assistant_access=None):
    from integrations.cadwiz_plugin.install_setup import atomic_write
    value = load()
    for name, setting in [('enabled', enabled), ('assistant_access', assistant_access)]:
        if setting is not None:
            if type(setting) is not bool:
                raise ValueError('Runtime control values must be true or false')
            value[name] = setting
    if not value['enabled']:
        value['assistant_access'] = False
    path = state_path()
    if value.get('error'):
        raise ValueError(value['error'])
    atomic_write(path, json.dumps({'schema': 1, **value}, indent=2))
    return value


def access_error():
    state = load()
    if not state['enabled']:
        return {'ok': False, 'error_code': 'CW-DISABLED', 'say_to_founder': 'CADWiz is disabled. FreeCAD can be used independently. Enable CADWiz from its workbench to reconnect.'}
    if not state['assistant_access']:
        return {'ok': False, 'error_code': 'CW-DISCONNECTED', 'say_to_founder': 'The AI connection is off. Everything else in CADWiz still works. To let your AI app work with FreeCAD, press Turn on AI connection in the CADWiz panel.'}
    return None
