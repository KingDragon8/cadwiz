"""Real-kernel handoff regression: mixed parts, unit-bearing controls and detached history."""
import hashlib
import json
import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
work = Path(os.environ.get('CADWIZ_HANDOFF_EVIDENCE', 'editability-handoff-evidence')).resolve()
work.mkdir(parents=True, exist_ok=False)
sys.path.insert(0, str(root/'freecad'))
if sys.platform in ('darwin', 'linux'):
    modules = [p for p in Path(sys.executable).resolve().parent.parent.rglob('FreeCAD*.so')
               if p.name == 'FreeCAD.so' or p.name.startswith('FreeCAD.cpython-')]
    assert len(modules) == 1
    sys.path.insert(0, str(modules[0].parent))
import FreeCAD as App
import Part
import Sketcher
import MeshPart
from CADWiz.integrations.ai_master.editability_report import inspect_parts, verify_handoff, parameter_preflight, _geometry
from CADWiz.integrations.ai_master.native_preservation import snapshot, failures

doc = App.newDocument('MixedHandoff')
sheet = doc.addObject('Spreadsheet::Sheet', 'Params')
sheet.set('A1', '8 mm'); sheet.setAlias('A1', 'Bore')
sheet.set('A2', '=A1 * 2');sheet.setAlias('A2', 'Derived')
for name, length in [('Motor', 10), ('Jackshaft', 15)]:
    body = doc.addObject('PartDesign::Body', name)
    sketch = body.newObject('Sketcher::SketchObject', name+'Profile')
    sketch.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 4), False)
    sketch.addConstraint(Sketcher.Constraint('Coincident', 0, 3, -1, 1))
    sketch.addConstraint(Sketcher.Constraint('Radius', 0, 4))
    sketch.setExpression('Constraints[1]', 'Params.Bore / 2')
    pad = body.newObject('PartDesign::Pad', name+'Pad');pad.Profile = sketch;pad.Length = length
    if name == 'Jackshaft':
        pad.setExpression('Length', 'Params.Derived')
mesh = doc.addObject('Mesh::Feature', 'ImportedPulley')
mesh.Label = 'Motor'  # Display labels can collide with another part's internal Name.
mesh.Mesh = MeshPart.meshFromShape(Shape=Part.makeBox(5, 5, 5), LinearDeflection=1, AngularDeflection=.5, Relative=False)
doc.recompute()
before_move = _geometry(doc)
mesh.Placement.Base = App.Vector(3, 0, 0)
doc.recompute()
assert _geometry(doc)['ImportedPulley'] != before_move['ImportedPulley'], 'Mesh placement changes must not be reported unchanged'
mesh.Placement.Base = App.Vector(0, 0, 0)
doc.recompute()
assert _geometry(doc) == before_move
source = work/'Original.FCStd';doc.saveAs(str(source))
source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
report = inspect_parts(doc)
assert report['counts']['native_history'] == 2 and report['counts']['mesh'] == 1, report
from CADWiz.integrations.ai_master.parametric_checks import drivers
assert 'Params.Derived' not in [item[4] for item in drivers(doc)], 'A derived formula must not become a mutable input'
assert 'MotorPad.Length2' not in [item[4] for item in drivers(doc)], 'An inactive/read-only property is not a working input'
assert parameter_preflight(doc, 'Motor')['counts']['native_history'] == 2
try:
    parameter_preflight(doc, 'ImportedPulley')
except ValueError:
    pass
else:
    raise AssertionError('An imported mesh cannot borrow another part\'s dimension controls')
doc, checked = verify_handoff(doc, work/'Checked.FCStd', parameters=['Params.Bore'])
assert checked['roundtrip'] and checked['source_unchanged'] and checked['verification_status'] == 'PARTIALLY VERIFIED', checked
assert checked['probes'][0]['changed_parts'] == ['Jackshaft', 'Motor'], checked
assert all(p['verified_parameters'] == ['Params.Bore'] for p in checked['parts'] if p['category'] == 'native_history')
assert checked['parts'][-1]['verification'] == 'NOT TESTED'
assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
primitive = App.newDocument('PartWorkbenchHistory')
box = primitive.addObject('Part::Box','Box');box.Length=10;box.Width=5;box.Height=3;primitive.recompute()
primitive_before=snapshot(primitive)
frozen=primitive.addObject('Part::Feature','Frozen');frozen.Shape=box.Shape.copy()
frozen.addProperty('App::PropertyLink','BaseFeature');frozen.BaseFeature=box;primitive.recompute()
assert failures(primitive_before,snapshot(primitive)), 'Standalone Part workbench history must not detach silently'
App.closeDocument(primitive.Name)
App.setActiveDocument(doc.Name)

# Exercise the public session, real worker and export result, not just the helper.
from CADWiz.integrations.cadwiz_plugin.session import PluginSession
os.environ['PYTHONPATH'] = os.pathsep.join(sys.path)
session = PluginSession(app=App, project_root=work/'projects', log_path=work/'calls.jsonl')
App.setActiveDocument(doc.Name)
health = session.call('model_health', {'document':doc.Name, 'parameters':['Params.Bore']})
assert health['ok'] and health['checked_copy_only'] and health['handoff']['roundtrip'], health
assert health['handoff']['parts'] and Path(health['handoff']['instructions_file']).is_file()
assert health['handoff']['model_sha256'] == hashlib.sha256(Path(health['handoff']['model_file']).read_bytes()).hexdigest()
assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
exported = session.call('export', {'document':doc.Name, 'format':'fcstd'})
assert exported['ok'] and exported.get('handoff'), exported
assert exported['handoff']['model_sha256'] == hashlib.sha256(Path(exported['path']).read_bytes()).hexdigest()
assert doc.Params.Bore.Unit == App.Units.Quantity('1 mm').Unit and abs(doc.Params.Bore.Value - 8) < 1e-8
assert checked['model_sha256'] == hashlib.sha256((work/'Checked.FCStd').read_bytes()).hexdigest()

# Old features stay in the file, but an independent final shape must be detected.
baseline = snapshot(doc)
body = doc.Motor
fixed = body.newObject('PartDesign::Feature', 'Flattened')
fixed.Shape = body.Tip.Shape.copy() if body.Tip is not fixed else doc.MotorPad.Shape.copy()
body.Tip = fixed;doc.recompute()
assert failures(baseline, snapshot(doc)), 'Retaining an abandoned tree is not preservation'
assert next(p for p in inspect_parts(doc)['parts'] if p['name'] == 'Motor')['category'] == 'fixed_shape'
doc, failed = verify_handoff(doc, work/'Detached.FCStd', parameters=['MotorPad.Length'])
assert failed['verification_status'] == 'VERIFICATION FAILED', failed
assert failed['probes'][0]['status'] == 'FAIL'
assert not next(p for p in failed['parts'] if p['name'] == 'Motor')['verified_parameters']

# Wrong requested control must not silently fall back to an unrelated passing test.
doc, missing = verify_handoff(doc, work/'Missing.FCStd', parameters=['Params.DoesNotExist'])
assert missing['requested_parameters_missing'] == ['Params.DoesNotExist'] and not missing['probes']
assert missing['verification_status'] == 'VERIFICATION FAILED'
assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
result = {'status':'PASS', 'freecad':App.Version()[:3], 'mixed_parts':True,
          'shared_unit_control_changes_both_parts_and_restores':True, 'source_unchanged':True,
          'detached_history_rejected':True, 'unchanged_geometry_not_verified':True,
          'standalone_part_history_protected':True,
          'missing_requested_control_not_substituted':True, 'file_hash_bound':True,
          'real_session_worker_and_native_export_reports':True,
          'qualification':'Real native kernel on disposable files; not physical fit or full release certification.'}
(work/'native-handoff-proof.json').write_text(json.dumps(result, indent=2))
print(json.dumps(result))
