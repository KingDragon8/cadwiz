"""Real Qt learning workflow fixture; no FreeCAD GUI or owner model is opened."""
import os
import sys
import json
from pathlib import Path
from types import SimpleNamespace as NS

ROOT=Path(__file__).resolve().parents[2]
if sys.platform!='darwin':os.environ['QT_QPA_PLATFORM']='offscreen'
if sys.platform in {'darwin','linux'}:
    resources=Path(sys.executable).resolve().parent.parent
    modules=[p for p in resources.rglob('FreeCAD*.so') if p.name=='FreeCAD.so' or p.name.startswith('FreeCAD.cpython-')]
    if len(modules)!=1:raise RuntimeError('Expected one native FreeCAD module')
    sys.path.insert(0,str(modules[0].parent))
sys.path.insert(0,str(ROOT/'freecad'))
import FreeCAD  # noqa: F401
from PySide import QtWidgets as W,QtGui as G
from CADWiz.integrations.cadwiz_plugin.slim_panel import _Panel,style_sheet,FOUNDER_BLUE

app=W.QApplication.instance() or W.QApplication([])
for name in ['arial.ttf','arialbd.ttf']:
    font=Path('C:/Windows/Fonts')/name
    if font.is_file():G.QFontDatabase.addApplicationFont(str(font))
content=W.QWidget();content.setObjectName('CADWiz_Slim_Panel');content.setStyleSheet(style_sheet(17))
layout=W.QVBoxLayout(content);button=W.QPushButton('Learn',content);layout.addWidget(button)
shared=[]
panel=NS(QtWidgets=W,content=content,learn_button=button,stop_animation=lambda:None,
         freeze_for_claude=lambda **request:(shared.append(request) or True))
button.clicked.connect(lambda:_Panel.show_learning(panel));content.show();app.processEvents()
button.click();app.processEvents()
assert button.isCheckable() and button.isChecked()
image=button.grab().toImage()
blue=sum(image.pixelColor(x,y).name().lower()==FOUNDER_BLUE.lower() for x in range(image.width()) for y in range(image.height()))
assert blue>100,blue
lesson=panel.learning;results=[]
for name,choice in lesson.mode_buttons.items():
    choice.click();app.processEvents()
    assert choice.isChecked() and name in lesson.preview.toPlainText()
    assert 'Paste it into your AI assistant' in lesson.status.text()
    assert lesson.dialog.frameGeometry().height()<=app.primaryScreen().availableGeometry().height()
    assert W.QApplication.clipboard().text()==lesson.preview.toPlainText()
    results.append({'style':name,'status':lesson.status.text(),'width':lesson.dialog.width(),'height':lesson.dialog.height()})
output=Path(os.environ.get('CADWIZ_RELIABILITY_EVIDENCE','founder-reliability-evidence')).resolve()
output.mkdir(parents=True,exist_ok=True)
lesson.dialog.grab().save(str(output/'learning-window.png'))
lesson.dialog.close();app.processEvents();assert not button.isChecked()
report={'status':'PASS','platform':sys.platform,'blue_pixels':blue,'modes':results,'closed_resets_selected':True,
        'scope':'Actual Qt widgets with a stubbed model-share boundary; native model sharing is tested separately.'}
(output/'learning-widget-proof.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps({'status':'PASS','platform':sys.platform,'modes':len(results),'blue_pixels':blue}))
