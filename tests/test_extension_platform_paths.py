"""Launch the real extension against normal per-user paths, without setup override."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from CADWiz.integrations.cadwiz_plugin import install_setup, aiwiz

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('platform,xdg', [('linux', None), ('linux', 'custom data'),
                                        ('linux', ''), ('linux', 'relative-data'),
                                        ('darwin', None), ('win32', None)])
def test_extension_finds_normal_user_runtime_and_relays_protocol(tmp_path, platform, xdg):
    node = shutil.which('node')
    assert node
    home = tmp_path/'home with spaces'
    env = {'HOME': str(home), 'USERPROFILE': str(home)}
    if platform == 'linux':
        if xdg is not None:
            env['XDG_DATA_HOME'] = str(tmp_path/xdg) if xdg == 'custom data' else xdg
        base = Path(env['XDG_DATA_HOME'])/'CADWiz' if xdg == 'custom data' else home/'.local/share/CADWiz'
    elif platform == 'darwin':
        base = home/'Library/Application Support/CADWiz'
    else:
        env['LOCALAPPDATA'] = str(tmp_path/'local app data')
        base = Path(env['LOCALAPPDATA'])/'CADWiz'
    base.mkdir(parents=True)
    addon = tmp_path/'addon'
    plugin = addon/'integrations/cadwiz_plugin'
    plugin.mkdir(parents=True)
    extension = ROOT/'freecad/CADWiz/Resources/claude-extension'
    manifest = json.loads((extension/'manifest.json').read_text())
    (addon/'Resources/claude-extension').mkdir(parents=True)
    (addon/'Resources/claude-extension/manifest.json').write_text(json.dumps(manifest))
    (plugin/'offline_launcher.py').write_text('import sys\nfor line in sys.stdin:\n print(line.strip(), flush=True)\n')
    (base/'runtime.json').write_text(json.dumps({'version':manifest['version'], 'python':sys.executable,'addon':str(addon)}))
    driver = tmp_path/'host.cjs'
    driver.write_text('''
const fs=require('node:fs'),vm=require('node:vm'),os=require('node:os');
const {PassThrough}=require('node:stream'),{EventEmitter}=require('node:events');
const realSpawn=require('node:child_process').spawn;
const host=new EventEmitter();host.platform=process.argv[3];host.env=JSON.parse(process.argv[4]);
host.stdin=new PassThrough();host.stdout=new PassThrough();host.stderr=new PassThrough();
host.stderr.on('data',b=>process.stderr.write(b));
let child,received='',done=false;
const timer=setTimeout(()=>finish(false),5000);
function finish(ok){if(done)return;done=true;clearTimeout(timer);if(child)child.kill();process.exitCode=ok?0:1;}
host.stdout.on('data',b=>{received+=b.toString();if(received.includes('"id":77'))finish(true);});
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),{
 require:n=>n==='node:os'?{...os,homedir:()=>host.env.HOME}:
 n==='node:child_process'?{spawn:(...a)=>{child=realSpawn(...a);child.on('error',()=>finish(false));return child;}}:require(n),
 process:host,console,__dirname:process.argv[5]
});
host.stdin.write('{"jsonrpc":"2.0","id":77,"method":"initialize"}\\n');
''')
    # Keep the child environment usable while explicitly removing the bypass.
    child_env = dict(os.environ)
    child_env.pop('CADWIZ_SETUP_DIR', None)
    child_env.pop('XDG_DATA_HOME', None)
    child_env.update(env)
    result = subprocess.run([node,str(driver),str(extension/'launcher.cjs'),platform,
                             json.dumps(child_env),str(extension)],capture_output=True,text=True,timeout=12)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('xdg', [None, '', 'relative-data', 'custom data'])
def test_linux_python_and_extension_agree_on_user_data_path(tmp_path, monkeypatch, xdg):
    monkeypatch.setattr(install_setup.sys, 'platform', 'linux')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path/'home')
    monkeypatch.delenv('CADWIZ_SETUP_DIR', raising=False)
    monkeypatch.delenv('XDG_DATA_HOME', raising=False)
    if xdg is not None:
        monkeypatch.setenv('XDG_DATA_HOME',str(tmp_path/xdg) if xdg == 'custom data' else xdg)
    expected = tmp_path/'custom data/CADWiz' if xdg == 'custom data' else tmp_path/'home/.local/share/CADWiz'
    assert install_setup.data_dir() == expected


def test_linux_claude_route_is_available_in_candidate_and_manifest():
    assert aiwiz.desktop_route('claude', 'linux')[2] is True
    manifest=json.loads((ROOT/'freecad/CADWiz/Resources/claude-extension/manifest.json').read_text())
    assert 'linux' in manifest['compatibility']['platforms']


@pytest.mark.parametrize('xdg', [None, '', 'relative-config', 'custom config'])
def test_linux_legacy_migration_uses_only_the_user_config_directory(tmp_path, monkeypatch, xdg):
    monkeypatch.setattr(install_setup.sys, 'platform', 'linux')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path/'home')
    monkeypatch.delenv('XDG_CONFIG_HOME', raising=False)
    if xdg is not None:
        monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path/xdg) if xdg == 'custom config' else xdg)
    base=tmp_path/'custom config' if xdg == 'custom config' else tmp_path/'home/.config'
    assert install_setup.claude_config_paths() == [base/'Claude/claude_desktop_config.json']
