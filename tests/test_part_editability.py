"""Mixed native/imported parts must not inherit a document-wide editability claim."""
from types import SimpleNamespace as NS
import pytest

from CADWiz.integrations.ai_master.editability_report import inspect_parts, parameter_preflight, plain_report, preserve_presentation
from CADWiz.integrations.ai_master.native_preservation import failures, requires_e3, snapshot


def test_unchanged_mesh_check_includes_global_assembly_placement():
    from CADWiz.integrations.ai_master.editability_report import _geometry
    mesh=NS(Name='Mesh',TypeId='Mesh::Feature',Mesh=NS(Topology=([NS(x=0,y=0,z=0)], [])))
    matrix=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
    mesh.getGlobalPlacement=lambda:NS(toMatrix=lambda:NS(A=matrix[:]))
    doc=NS(Objects=[mesh])
    original=_geometry(doc)
    matrix[3]=5
    assert _geometry(doc)!=original
    matrix[3]=0
    assert _geometry(doc)==original


def fixture():
    sketch = NS(Name='Sketch', Label='Profile', TypeId='Sketcher::SketchObject', Constraints=[], OutList=[],
                State=[], ExpressionEngine=[], Geometry=[], FullyConstrained=False)
    pad = NS(Name='Pad', Label='Pad', TypeId='PartDesign::Pad', OutList=[sketch], State=[],
             PropertiesList=['Length'], ExpressionEngine=[], Length=10)
    body = NS(Name='Body', Label='Neck', TypeId='PartDesign::Body', Tip=pad, Group=[sketch,pad],
              State=[], ExpressionEngine=[], InList=[], OutList=[sketch,pad])
    mesh = NS(Name='Pulley', Label='Imported pulley', TypeId='Mesh::Feature', State=[], ExpressionEngine=[], InList=[], OutList=[])
    return NS(Objects=[body,pad,sketch,mesh]),body,pad,sketch,mesh


def test_mixed_file_reports_each_part_and_does_not_certify_history_presence():
    doc,*_=fixture()
    report=inspect_parts(doc)
    assert report['counts']['native_history']==1 and report['counts']['mesh']==1
    native,mesh=report['parts']
    assert native['controls'][0]['parameter']=='Pad.Length'
    assert native['verification']=='NOT TESTED' and not native['verified_parameters']
    assert mesh['controls']==[] and 'original sketches' in mesh['instructions']
    assert 'not verified' in plain_report(report)


def test_readonly_feature_dimensions_are_not_offered_as_editable_inputs():
    doc,body,pad,sketch,mesh=fixture()
    pad.PropertiesList.append('Length2');pad.Length2=10
    pad.getEditorMode=lambda prop:['ReadOnly'] if prop=='Length2' else []
    assert [c['parameter'] for c in inspect_parts(doc)['parts'][0]['controls']]==['Pad.Length']


def test_parameter_preflight_rejects_selected_mesh_without_blocking_native_part():
    doc,*_=fixture()
    with pytest.raises(ValueError,match='No dimension edit was started'):
        parameter_preflight(doc,'Pulley')
    assert parameter_preflight(doc,'Body')['counts']['native_history']==1
    with pytest.raises(ValueError,match='missing or ambiguous'):
        parameter_preflight(doc,'Unknown')


def test_exact_internal_name_wins_over_a_different_parts_display_label():
    doc,body,pad,sketch,mesh=fixture()
    mesh.Label='Body'
    assert parameter_preflight(doc,'Body')['counts']['native_history']==1
    body.Label=mesh.Label='Repeated label'
    with pytest.raises(ValueError,match='missing or ambiguous'):
        parameter_preflight(doc,'Repeated label')


def test_session_cannot_apply_a_different_parts_parameters_to_the_selected_mesh():
    from CADWiz.integrations.cadwiz_plugin.session import PluginSession, PlainError
    doc,*_=fixture(); calls=[]
    session=PluginSession.__new__(PluginSession)
    session._document=lambda _document:doc
    session._executor=lambda _document:NS(set_parameters=lambda values,note:calls.append(values))
    with pytest.raises(PlainError,match='No dimension edit was started'):
        session._edit_object(object='Pulley',parameters={'Pad.Length':20})
    assert not calls


def test_unused_sketch_and_old_pad_do_not_make_a_flattened_body_editable():
    doc,body,pad,sketch,mesh=fixture()
    fixed=NS(Name='Flattened', TypeId='PartDesign::Feature', OutList=[pad], State=[], PropertiesList=[], ExpressionEngine=[])
    body.Tip=fixed
    doc.Objects.append(fixed)
    report=inspect_parts(doc)
    part=next(p for p in report['parts'] if p['name']=='Body')
    assert part['category']=='fixed_shape' and not part['controls']


def test_history_guard_rejects_detachment_even_when_old_features_are_retained():
    before={'features':{},'sketches':{},'active_histories':{'Body':['Pad','Sketch']},'control_links':{'Body':['Params.Bore']}}
    after={**before,'active_histories':{'Body':[]},'control_links':{'Body':[]}}
    messages=failures(before,after)
    assert any('no longer depends' in p for p in messages)
    assert any('dimension controls' in p for p in messages)


def test_standalone_part_workbench_history_is_protected_too():
    shape=NS(isNull=lambda:False)
    box=NS(Name='Box',Label='Box',TypeId='Part::Box',Shape=shape,State=[],InList=[],OutList=[],
           PropertiesList=['Length'],ExpressionEngine=[],Length=10)
    doc=NS(Objects=[box]);before=snapshot(doc)
    fixed=NS(Name='Frozen',Label='Frozen',TypeId='Part::Feature',Shape=shape,State=[],InList=[],OutList=[box],
             PropertiesList=[],ExpressionEngine=[])
    box.InList=[fixed];doc.Objects.append(fixed)
    messages=failures(before,snapshot(doc))
    assert any('no longer depends' in message for message in messages)


def test_abandoned_constrained_sketch_does_not_invent_an_e3_baseline():
    state={'features':{},'sketches':{'OldSketch':{'functional':True,'fully_constrained':True}},'active_histories':{'Body':[]}}
    assert not requires_e3(new_design=False,baseline=state)


def test_broken_feature_and_custom_dependencies_are_not_portability_success():
    doc,body,pad,sketch,mesh=fixture()
    pad.State=['Invalid']
    assert inspect_parts(doc)['parts'][0]['category']=='broken_dependencies'
    pad.State=[];pad.TypeId='PartDesign::FeaturePython'
    assert inspect_parts(doc)['parts'][0]['category']=='custom_feature'
    pad.TypeId='PartDesign::Pad';pad.OutList.append(body)  # A cyclic link cannot hang inspection.
    assert inspect_parts(doc)['parts'][0]['category']=='native_history'


def test_headless_handoff_keeps_gui_resources_without_replacing_geometry(tmp_path):
    import zipfile
    source=tmp_path/'source.FCStd';output=tmp_path/'checked.FCStd'
    with zipfile.ZipFile(source,'w') as z:
        z.writestr('GuiDocument.xml','<GuiDocument><ColorList file="ShapeAppearance"/></GuiDocument>')
        z.writestr('ShapeAppearance',b'original colors')
    with zipfile.ZipFile(output,'w') as z:
        z.writestr('Document.xml','<Document><Shape file="Shape.brp"/></Document>')
        z.writestr('Shape.brp',b'checked geometry')
    assert 'Preserved' in preserve_presentation(source,output)
    with zipfile.ZipFile(output) as z:
        assert z.read('ShapeAppearance')==b'original colors' and z.read('Shape.brp')==b'checked geometry'
        assert 'GuiDocument.xml' in z.namelist()
