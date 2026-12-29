import ast
from pathlib import Path
from types import SimpleNamespace as NS
import sys
import types

from CADWiz.integrations.ai_master.adopted_executor import AdoptedExecutor
from CADWiz.ai_freecad_core.ai_master.adopted import measured_diff
from CADWiz.integrations.cadwiz_plugin.session import PluginSession
from CADWiz.integrations.cadwiz_plugin.build_progress import MODEL_TOOLS

ROOT=Path(__file__).resolve().parents[1]

def worker_function(name, extra=None):
    tree=ast.parse((ROOT/'freecad/CADWiz/integrations/ai_master/worker.py').read_text(encoding='utf8'))
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
    ns={'__builtins__':__builtins__,'__name__':'CADWiz.integrations.ai_master.worker','__package__':'CADWiz.integrations.ai_master',**(extra or {})}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(ROOT/'freecad/CADWiz/integrations/ai_master/worker.py'),'exec'),ns)
    return ns[name]

def test_b1_empty_document_remeasurement_is_normal(tmp_path):
    executor=AdoptedExecutor.__new__(AdoptedExecutor)
    executor.store=NS(current=lambda:None)
    executor._latest_file=lambda:tmp_path/'empty.FCStd'
    executor.project=NS(object_folder=lambda _:tmp_path,folder=tmp_path)
    executor.object_name='Empty';executor._facts={};executor._opening={};executor.adoption={}
    executor._run_worker=lambda _: {'ok':True,'note':'no solid shape yet: empty document'}
    assert executor.build(None)['success']
    assert executor.measure([])['facts']=={}
    assert 'no solid' in executor.measure([])['summary'].lower()

def test_b2_opening_is_measured_despite_dense_shape_heuristic():
    calls=[]
    opening={'which':'bottom','inside':{'width_mm':52}}
    fn=worker_function('_bottom_opening',{'_opening':lambda shape,which:(calls.append(which) or opening)})
    assert fn(object(),NS(hollow=False))==opening
    assert calls==['bottom']

def test_b3_volume_only_change_has_cubic_units():
    diff=measured_diff({'volume_mm3':26900},{'volume_mm3':24900})
    assert 'volume' in diff
    assert '26.9' in diff and '24.9' in diff and 'cm' in diff
    assert 'no measurable change' not in diff

def test_b4_render_has_real_activity_feedback():
    assert 'render' in MODEL_TOOLS
    from CADWiz.integrations.cadwiz_plugin.build_progress import ProgressState
    state=ProgressState()
    assert state.sample(NS(active_tool='render',active_started=20),'project',25)==('Working in FreeCAD',5,True)

def test_b5_script_stdout_is_returned_even_when_geometry_is_rejected(monkeypatch):
    # Actual worker function and actual script exec; isolate CAD libraries and the
    # one-job sandbox so this regression does not launch a GUI or touch a model.
    for name in ['FreeCAD','Part','CADWiz.integrations.mcp_tools.cadwiz_sandbox','matplotlib','matplotlib.pyplot','mpl_toolkits','mpl_toolkits.mplot3d','mpl_toolkits.mplot3d.art3d']:
        monkeypatch.setitem(sys.modules,name,types.ModuleType(name))
    sys.modules['FreeCAD'].setActiveDocument=lambda _:None
    sys.modules['matplotlib'].use=lambda _:None
    sys.modules['mpl_toolkits.mplot3d.art3d'].Poly3DCollection=object
    import CADWiz.integrations.mcp_tools as tools_package
    sandbox=sys.modules['CADWiz.integrations.mcp_tools.cadwiz_sandbox'];monkeypatch.setattr(tools_package,'cadwiz_sandbox',sandbox,raising=False);sandbox.SandboxPolicy=lambda _:None
    sandbox.make_sandbox_globals=lambda *args:{'__builtins__':__builtins__}
    sandbox.harden_process=lambda _:True
    import CADWiz.integrations.ai_master.parametric_checks as checks
    monkeypatch.setattr(checks,'final_shapes',lambda _: {})
    monkeypatch.setattr(checks,'native_evidence',lambda _: {'functional_tree':False})
    doc=NS(Name='Draft',Objects=[],getObject=lambda _:None,recompute=lambda:None)
    fn=worker_function('_job_edit_existing',{'_open_any':lambda _:(doc,'fcstd'),'_main_shape':lambda _:(None,[]),'sys':sys,'traceback':__import__('traceback'),'_progress':lambda _:lambda _message:None})
    record={}
    fn({'source_path':'unused','project_dir':'unused','script':'print("Diagnostic width: 52 mm")'},record)
    assert record['ok'] is False
    assert 'Diagnostic width: 52 mm' in record['stdout']

def draft_session(tmp_path):
    documents={}
    def new_document(name):
        doc=NS(Name=name,Label=name,Objects=[],FileName='')
        def save(path):
            doc.FileName=path;Path(path).write_bytes(b'empty document')
        doc.saveAs=save;documents[name]=doc;app.ActiveDocument=doc
        return doc
    app=NS(ActiveDocument=None,newDocument=new_document,listDocuments=lambda:documents,setActiveDocument=lambda _:None)
    session=PluginSession.__new__(PluginSession)
    session.app=app;session.gui=None;session.project=NS(folder=tmp_path);session.document_authority=None
    session.state={};session.log_path=tmp_path/'calls.jsonl';session._failed_engineering_intents=set()
    session._document=lambda name=None:next(d for d in documents.values() if not name or name in [d.Name,d.FileName])
    session._attach_report=lambda *args:None
    outcomes=[{'success':False,'error':'Rejected construction','health':{'roundtrip':False}}, {'success':True,'stdout':'Done'}]
    executor=NS(edit_existing=lambda *args:outcomes.pop(0),current_state=lambda:{})
    session._executor=lambda _:executor
    return session,documents,outcomes

def test_b6_explicit_retry_reuses_only_failed_empty_draft(tmp_path):
    session,documents,_=draft_session(tmp_path)
    first=session.call('build_model',{'code':'first attempt','new_document':'Phone case'})
    assert first['ok'] is False
    second=session.call('build_model',{'code':'corrected code','new_document':'Phone case'})
    assert second['ok'] is True,second
    assert len(documents)==1

def test_b6_never_retargets_or_overwrites_work(tmp_path):
    session,documents,_=draft_session(tmp_path)
    session.call('build_model',{'code':'first attempt','new_document':'Phone case'})
    different=session.call('build_model',{'code':'other','new_document':'Other project'})
    assert different['ok'] is False
    next(iter(documents.values())).Objects.append(NS(Name='UnsavedSketch'))
    nonempty=session.call('build_model',{'code':'overwrite','new_document':'Phone case'})
    assert nonempty['ok'] is False
    assert len(documents)==1


def test_b5_stdout_is_bounded_and_restored_on_failure():
    from CADWiz.integrations.ai_master.script_output import ScriptOutput
    import pytest
    previous=sys.stdout
    with pytest.raises(ValueError):
        with ScriptOutput() as output:
            print('x'*100000)
            raise ValueError('actual script failure')
    assert len(output.text)==output.LIMIT
    assert output.truncated
    assert sys.stdout is previous


def test_b6_external_file_changes_block_draft_reuse(tmp_path):
    session,documents,_=draft_session(tmp_path)
    session.call('build_model',{'code':'first attempt','new_document':'Phone case'})
    Path(next(iter(documents.values())).FileName).write_bytes(b'external change')
    assert not session.call('build_model',{'code':'second','new_document':'Phone case'})['ok']


def test_b2_dense_heuristic_does_not_claim_solid_throughout():
    from CADWiz.integrations.ai_master.freecad_facts import _hollow_and_wall
    shape=NS(Volume=40000,Area=10000,Shells=[object()])
    assert _hollow_and_wall(shape,(70,40,15))==(None,None)
