"""Real Qt disable/re-enable lifecycle in an isolated offscreen fixture, not owner GUI."""
import os,sys,tempfile,json
from pathlib import Path
from types import SimpleNamespace
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
work=Path(os.environ.get('CADWIZ_RUNTIME_CONTROL_EVIDENCE','runtime-control-evidence')).resolve()
work.mkdir(parents=True,exist_ok=False)
os.environ['LOCALAPPDATA']=str(work/'local')
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'freecad'))
sys.path.insert(0,str(Path(sys.executable).resolve().parent.parent/'lib'))
if sys.platform in ('darwin','linux'):
    resources=Path(sys.executable).resolve().parent.parent
    modules=[p for p in resources.rglob('FreeCAD*.so') if p.name=='FreeCAD.so' or p.name.startswith('FreeCAD.cpython-')]
    if len(modules)!=1:raise RuntimeError('Expected one native FreeCAD module')
    sys.path.insert(0,str(modules[0].parent))
import FreeCAD  # Initializes the supported PySide compatibility module; no GUI.
from PySide import QtWidgets,QtCore
from CADWiz.integrations.cadwiz_plugin import runtime_control as control,addon
app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
window=QtWidgets.QMainWindow();window.resize(1000,700)
dock=QtWidgets.QDockWidget('CADWiz',window);dock.setObjectName(addon.DOCK_OBJECT_NAME)
area=getattr(QtCore.Qt,'RightDockWidgetArea',None)
if area is None:area=QtCore.Qt.DockWidgetArea.RightDockWidgetArea
window.addDockWidget(area,dock)
old=QtWidgets.QWidget(dock);dock.setWidget(old)
timer=QtCore.QTimer(dock);timer.start(100)
stopped=[]
addon._dock=dock;addon._bridge=SimpleNamespace(stop=lambda:stopped.append(True),cancel_operations=lambda:None)
real_import=addon.import_module
addon.import_module=lambda name:SimpleNamespace(getMainWindow=lambda:window) if name=='FreeCADGui' else real_import(name)
addon.disable_runtime();app.processEvents()
assert control.load()['enabled'] is False and control.load()['assistant_access'] is False
assert stopped==[True] and not timer.isActive()
assert dock.findChild(QtWidgets.QPushButton,'CADWiz_Enable') is not None
assert addon.start_bridge() is None
callbacks=[]
addon.start_bridge=lambda:callbacks.append('start')
addon.show_panel=lambda:callbacks.append('show')
dock.findChild(QtWidgets.QPushButton,'CADWiz_Enable').click();app.processEvents()
assert control.load()=={'enabled':True,'assistant_access':False}
assert callbacks==['start','show']
result={'status':'PASS','disabled_persisted':True,'bridge_stopped':True,'polling_timer_stopped':True,'disabled_startup_refuses_bridge':True,'real_qt_enable_button':True,'reenable_does_not_reconnect':True,'qualification':'Isolated real Qt fixture; native CAD document/window and real OS restart qualification are separate.'}
(work/'runtime-controls-proof.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
