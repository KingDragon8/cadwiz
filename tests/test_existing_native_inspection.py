import ast
from pathlib import Path
from types import SimpleNamespace as NS


def function(name, namespace):
    path=Path(__file__).resolve().parents[1]/'freecad/CADWiz/integrations/ai_master/worker.py'
    node=next(n for n in ast.parse(path.read_text(encoding='utf8')).body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),namespace)
    return namespace[name]


def test_native_feature_history_does_not_run_a_fixed_solid_reverse_engineering_scan():
    doc=NS(Objects=[NS(TypeId='PartDesign::Body'),NS(TypeId='PartDesign::Revolution')])
    result=function('_construction',{})(doc)
    assert result['kind']=='native feature history' and result['feature_history'] is True


def test_expensive_optional_sections_are_disclosed_and_not_reported_as_solid():
    called=[]
    fn=function('_inspection_opening',{'_bottom_opening':lambda *a:called.append(a) or {'inside':{'width_mm':52}}})
    result=fn(NS(Faces=[None]*500),None)
    assert result['status']=='not_measured' and not called and 'section tool' in result['reason']
    assert fn(NS(Faces=[None]*10),None)['inside']['width_mm']==52 and called
