import os,sys,json,ast,math
from pathlib import Path
root=Path(__file__).resolve().parents[2]
work=Path(os.environ.get('CADWIZ_RELIABILITY_EVIDENCE','founder-reliability-evidence')).resolve();work.mkdir(parents=True,exist_ok=False)
os.environ['LOCALAPPDATA']=str(work/'local')
sys.path.insert(0,str(root/'freecad'))
# Native macOS/Linux Python needs its own bundle's FreeCAD extension directory.
if sys.platform in {'darwin','linux'}:
 resources=Path(sys.executable).resolve().parent.parent
 modules=[p for p in resources.rglob('FreeCAD*.so') if p.name=='FreeCAD.so' or p.name.startswith('FreeCAD.cpython-')]
 if len(modules)!=1: raise RuntimeError(f'Expected one native FreeCAD module: {modules}')
 sys.path.insert(0,str(modules[0].parent))
import FreeCAD,Part
from types import SimpleNamespace
from CADWiz.integrations.cadwiz_plugin.session import PluginSession
from CADWiz.integrations.ai_master.freecad_facts import _hollow_and_wall
from CADWiz.integrations.ai_master.shape_box import tight_box
tree=ast.parse((root/'freecad/CADWiz/integrations/ai_master/worker.py').read_text(encoding='utf8'))
ns={'math':math,'__name__':'CADWiz.integrations.ai_master.worker','__package__':'CADWiz.integrations.ai_master'}
for name in ['_tight','_loops_at','_opening','_bottom_opening']:
 node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
 exec(compile(ast.Module(body=[node],type_ignores=[]),'worker.py','exec'),ns)
case=Part.makeBox(70,40,15).cut(Part.makeBox(52,10,7.4,FreeCAD.Vector(9,15,3.8)))
case=case.cut(Part.makeCylinder(0.5,20,FreeCAD.Vector(35,-1,7.5),FreeCAD.Vector(0,1,0)))
assert case.isValid()
box=tight_box(case)
assert _hollow_and_wall(case,(box.XLength,box.YLength,box.ZLength))[0] is None
# Also exercise a legacy false estimate: it must never suppress the section scan.
opening=ns['_bottom_opening'](case,SimpleNamespace(hollow=False))
assert abs(opening['inside']['width_mm']-52)<.01,opening
assert 3.8<opening['height_mm']<11.2
assert 'inside' not in ns['_bottom_opening'](Part.makeBox(70,40,15),SimpleNamespace(hollow=False))
session=PluginSession(app=FreeCAD,project_root=work/'projects',log_path=work/'calls.jsonl')
first=session.call('build_model',{'code':'print("FIRST_REJECTION_DIAGNOSTIC")','new_document':'Founder test'})
assert not first['ok'],first
assert 'FIRST_REJECTION_DIAGNOSTIC' in first.get('stdout',''),first
inspect=session.call('inspect_document',{'document':session.document_authority.target_name})
assert inspect['ok'],inspect
assert 'no solid' in inspect['measurements'].lower(),inspect
code='''
import Part, Sketcher
body=doc.addObject('PartDesign::Body','Body')
sketch=doc.addObject('Sketcher::SketchObject','Profile')
body.addObject(sketch)
points=[(0,0),(20,0),(20,10),(0,10)]
for i in range(4):
 a,b=points[i],points[(i+1)%4]
 index=sketch.addGeometry(Part.LineSegment(App.Vector(*a,0),App.Vector(*b,0)),False)
 sketch.addConstraint(Sketcher.Constraint('Block',index))
pad=body.newObject('PartDesign::Pad','Pad')
pad.Profile=sketch
pad.Length=5
doc.recompute()
sketch.Visibility=False
print('SUCCESS_DIAGNOSTIC: width=20, depth=10, height=5')
'''.replace('App.Vector(*a,0)','App.Vector(a[0],a[1],0)').replace('App.Vector(*b,0)','App.Vector(b[0],b[1],0)')
second=session.call('build_model',{'code':code,'new_document':'Founder test'})
assert second['ok'],second
assert 'SUCCESS_DIAGNOSTIC' in second.get('stdout',''),second
assert len(FreeCAD.listDocuments())==1,list(FreeCAD.listDocuments())
result={'opening_fixture':opening,'freecad':FreeCAD.Version()[:3],'first':first,'inspection':inspect,'retry':second,'headless_document_count':len(FreeCAD.listDocuments()),'note':'Isolated headless kernel/session and actual sandboxed worker. Not owner GUI or full distribution certification.'}
(work/'session-proof.json').write_text(json.dumps(result,indent=2,default=str),encoding='utf8')
print(json.dumps({'first_ok':first['ok'],'inspection_ok':inspect['ok'],'retry_ok':second['ok'],'stdout':second.get('stdout'),'documents':len(FreeCAD.listDocuments())}))
