"""Exercise the launcher with host-provided streams independent of OS fd0/fd1."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]


def test_embedded_host_streams_reach_python_and_return_initialize(tmp_path):
    node=shutil.which('node')
    assert node, 'Node is required for the extension transport regression'
    addon=tmp_path/'addon'; extension=tmp_path/'extension'; setup=tmp_path/'setup'
    for path in (addon/'integrations/cadwiz_plugin',addon/'Resources/claude-extension',extension,setup):
        path.mkdir(parents=True,exist_ok=True)
    launcher=ROOT/'freecad/CADWiz/Resources/claude-extension/launcher.cjs'
    manifest={'version':'transport-test'}
    (extension/'manifest.json').write_text(json.dumps(manifest))
    (addon/'Resources/claude-extension/manifest.json').write_text(json.dumps(manifest))
    (setup/'runtime.json').write_text(json.dumps(dict(version='transport-test',python=sys.executable,addon=str(addon))))
    (addon/'integrations/cadwiz_plugin/offline_launcher.py').write_text(
        'import sys,json\nfor line in sys.stdin:\n q=json.loads(line);print(json.dumps({"jsonrpc":"2.0","id":q["id"],"result":{"protocolVersion":"2025-11-25"}}),flush=True)\n')
    driver=tmp_path/'host.cjs'
    driver.write_text('''
const fs=require('node:fs'),vm=require('node:vm'),{PassThrough}=require('node:stream'),{EventEmitter}=require('node:events');
const spawn=require('node:child_process').spawn;
const host=new EventEmitter();host.env={...process.env,CADWIZ_SETUP_DIR:process.argv[3]};host.platform=process.platform;
host.stdin=new PassThrough();host.stdout=new PassThrough();host.stderr=new PassThrough();
let child,received='';host.stdout.on('data',b=>received+=b.toString());
const pending=setTimeout(()=>finish(false),2000);
function finish(ok){clearTimeout(pending);if(child)child.kill();process.exitCode=ok?0:1;if(!ok)console.error('Host initialize did not reach Python and return through host streams');}
host.stdout.on('data',()=>{if(received.includes('"id": 19'))finish(true);});
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),{
 require:n=>n==='node:child_process'?{spawn:(...args)=>{child=spawn(...args);return child;}}:require(n),
 process:host,console,__dirname:process.argv[4]
});
host.stdin.write(JSON.stringify({jsonrpc:'2.0',id:19,method:'initialize',params:{}})+'\\n');
''')
    result=subprocess.run([node,str(driver),str(launcher),str(setup),str(extension)],capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr


def test_embedded_host_initializes_real_cadwiz_and_lists_tools(tmp_path):
    python=os.environ.get('CADWIZ_TEST_FREECAD_PYTHON')
    if not python:
        pytest.skip('Native FreeCAD Python is required; native platform CI supplies it')
    node=shutil.which('node'); assert node
    setup=tmp_path/'Private data with spaces'/'CADWiz';setup.mkdir(parents=True)
    extension=ROOT/'freecad/CADWiz/Resources/claude-extension'
    version=json.loads((extension/'manifest.json').read_text())['version']
    (setup/'runtime.json').write_text(json.dumps(dict(version=version,python=python,addon=str(ROOT/'freecad/CADWiz'))))
    driver=tmp_path/'real-host.cjs'
    driver.write_text('''
const fs=require('node:fs'),vm=require('node:vm'),{PassThrough}=require('node:stream'),{EventEmitter}=require('node:events');
const spawn=require('node:child_process').spawn;
const host=new EventEmitter();host.env={...process.env,LOCALAPPDATA:process.argv[3],CADWIZ_CLIENT_APP:'claude'};host.platform=process.platform;
if(host.platform==='linux'){
 delete host.env.CADWIZ_SETUP_DIR;
 host.env.XDG_DATA_HOME=require('node:path').dirname(process.argv[3]);
} else host.env.CADWIZ_SETUP_DIR=process.argv[3];
host.stdin=new PassThrough();host.stdout=new PassThrough();host.stderr=new PassThrough();
let child,buffer='',done=false;host.stderr.on('data',()=>{});
const timer=setTimeout(()=>finish(false,'initialize/tools-list timeout'),45000);
function finish(ok,why){if(done)return;done=true;clearTimeout(timer);if(child)child.kill();if(!ok)console.error(why);process.exitCode=ok?0:1;}
function send(message){host.stdin.write(JSON.stringify(message)+'\\n');}
host.stdout.on('data',chunk=>{
 buffer+=chunk.toString();let i;
 while((i=buffer.indexOf('\\n'))>=0){const line=buffer.slice(0,i);buffer=buffer.slice(i+1);if(!line.trim())continue;
  let r;try{r=JSON.parse(line);}catch{finish(false,'non-JSON protocol output');return;}
  if(r.error){finish(false,'MCP error response');return;}
  if(r.id===19){if(r.result?.serverInfo?.name!=='CADWiz'){finish(false,'wrong server identity');return;}
   send({jsonrpc:'2.0',method:'notifications/initialized'});send({jsonrpc:'2.0',id:20,method:'tools/list',params:{}});
  }
  if(r.id===20){const names=new Set((r.result?.tools||[]).map(t=>t.name));finish(names.has('inspect_document')&&names.has('connection_status'),'required tools missing');}
 }
});
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),{
 require:n=>n==='node:child_process'?{spawn:(...args)=>{child=spawn(...args);child.on('error',()=>finish(false,'child launch failed'));return child;}}:require(n),
 process:host,console,__dirname:process.argv[4]
});
send({jsonrpc:'2.0',id:19,method:'initialize',params:{protocolVersion:'2025-11-25',capabilities:{},clientInfo:{name:'Embedded host transport qualification',version:'1'}}});
''')
    result=subprocess.run([node,str(driver),str(extension/'launcher.cjs'),str(setup),str(extension)],capture_output=True,text=True,timeout=55)
    assert result.returncode==0,result.stderr
