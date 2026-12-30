# SPDX-License-Identifier: LGPL-2.1-or-later
"""What a new user meets while connecting an AI app, played in the real FreeCAD window.

Opened by FreeCAD itself (see run_first_connection_simulation.sh), with the real CADWiz
panel, in a disposable profile, once per FreeCAD theme. It presses the real buttons and
reads every window that comes up, the way a person would:
  * Can the words be read? The contrast is measured from the picture on the screen.
  * Are they words? No support codes or programmer's terms.
  * Did it work, on a computer that already had an older CADWiz?
Nothing is sent anywhere: opening Claude or a web page is recorded, not done.
See docs/FAILURE-MODES.md for the failures these scenes stand for.
"""
import json
import os
import re
import sys
import traceback
from collections import Counter
from pathlib import Path

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

THEME = os.environ['CADWIZ_SIM_THEME']
OUT = Path(os.environ['CADWIZ_SIM_OUT'])
OUT.mkdir(parents=True, exist_ok=True)
MIN_CONTRAST = 4.5                      # WCAG AA for ordinary text
JARGON = re.compile(r"\bCW-[A-Z]|\bMCP\b|\bSTDIO\b|\bconnector settings\b|\bheartbeat\b|\blegacy\b|Traceback|Errno", re.I)
OLD = [r"C:\Users\Sam\AppData\Roaming\FreeCAD\v1-1\Mod\CADWiz\src\integrations\cadwiz_plugin\server.py",
       r"C:\Users\Sam\AppData\Roaming\FreeCAD\v1-1\Mod\CADWiz\src\integrations\cadwiz_plugin\offline_launcher.py"]
findings, seen, scenes = [], [], []


def spin(ms=60):
    loop = QtCore.QEventLoop()
    QtCore.QTimer.singleShot(ms, loop.quit)
    getattr(loop, 'exec', None)() if hasattr(loop, 'exec') else loop.exec_()


def luminance(rgb):
    part = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb)]
    return .2126 * part[0] + .7152 * part[1] + .0722 * part[2]


def ratio(a, b):
    a, b = sorted((luminance(a), luminance(b)), reverse=True)
    return (a + .05) / (b + .05)


def contrast(widget):
    """The background is the commonest colour; the words are whatever differs from it most.
    Cut out of the picture of its whole window: a label alone loses its see-through background."""
    corner = widget.mapTo(widget.window(), QtCore.QPoint(0, 0))
    return contrast_of(_picture(widget.window()).copy(QtCore.QRect(corner, widget.size())))


def contrast_of(image):
    if image.width() < 6 or image.height() < 6:
        return None
    colours = Counter()
    for y in range(0, image.height()):
        for x in range(0, image.width()):
            c = image.pixelColor(x, y)
            colours[(c.red() // 8 * 8, c.green() // 8 * 8, c.blue() // 8 * 8)] += 1
    ground = colours.most_common(1)[0][0]
    return max((ratio(c, ground) for c, n in colours.items() if n >= 3), default=1.0)


_pictures = {}


def _picture(window):
    if id(window) not in _pictures:
        _pictures[id(window)] = window.grab().toImage()
    return _pictures[id(window)]


def words_of(widget):
    return re.sub(r"<[^>]+>|&(?=\w)", "", widget.text()).strip()


def read(window, scene):
    """Everything a person would read in this window."""
    _pictures.clear()
    edge = window.mapTo(window.window(), QtCore.QPoint(0, 0))
    shown = QtCore.QRect(edge, window.size())
    for kind in (QtWidgets.QLabel, QtWidgets.QAbstractButton):
        for w in window.findChildren(kind):
            if not w.isVisible() or not w.isEnabled() or not words_of(w):
                continue
            text = words_of(w)
            area = QtCore.QRect(w.mapTo(w.window(), QtCore.QPoint(0, 0)), w.size())
            if not shown.contains(area) or w.visibleRegion().boundingRect().height() < w.height():
                continue            # scrolled out of sight
            if re.fullmatch(r"[\W_\d]+", text):
                continue
            value = contrast(w)
            if value is not None and value < MIN_CONTRAST:
                findings.append({'scene': scene, 'problem': 'cannot be read', 'contrast': round(value, 2), 'text': text[:90]})
    for box in window.findChildren(QtWidgets.QGroupBox):
        if not box.isVisible() or not box.title():
            continue
        option = QtWidgets.QStyleOptionGroupBox()
        box.initStyleOption(option)
        style = QtWidgets.QStyle
        head = box.style().subControlRect(style.ComplexControl.CC_GroupBox, option, style.SubControl.SC_GroupBoxLabel, box)
        if not box.visibleRegion().boundingRect().contains(head):
            continue            # scrolled out of sight
        head.translate(box.mapTo(box.window(), QtCore.QPoint(0, 0)))
        if head.isEmpty() or not shown.contains(head):
            continue
        value = contrast_of(_picture(box.window()).copy(head))
        if value is not None and value < MIN_CONTRAST:
            findings.append({'scene': scene, 'problem': 'heading cannot be read', 'contrast': round(value, 2), 'text': box.title()})
    for bar in window.findChildren(QtWidgets.QTabBar):
        for i in range(bar.count() if bar.isVisible() else 0):
            place = bar.tabRect(i)
            place.translate(bar.mapTo(bar.window(), QtCore.QPoint(0, 0)))
            value = contrast_of(_picture(bar.window()).copy(place.adjusted(3, 3, -3, -3)))
            if value is not None and value < MIN_CONTRAST:
                findings.append({'scene': scene, 'problem': 'tab cannot be read', 'contrast': round(value, 2), 'text': bar.tabText(i)})
    for w in window.findChildren(QtWidgets.QLabel):
        if w.isVisible() and '<a ' in w.text() and 'color' not in w.text():
            link = w.palette().color(QtGui.QPalette.Link)
            ground = w.palette().color(QtGui.QPalette.Window)
            findings.append({'scene': scene, 'problem': 'link takes its colour from the theme (' + link.name() + ' on ' + ground.name() + ')',
                             'text': words_of(w)[:90]})


def jargon(text, scene):
    found = JARGON.search(text)
    if found:
        findings.append({'scene': scene, 'problem': 'not plain words: ' + found[0], 'text': text[:160]})


def play(name, act, answers, expect=None):
    """Press something, then answer each window that comes up. `answers`: button names."""
    answers, shown = list(answers), []

    def watch():
        window = QtWidgets.QApplication.activeModalWidget()
        if window is None or getattr(window, 'seen_by_simulation', False):
            timer.start(40)
            return
        window.seen_by_simulation = True
        text = window.text() if hasattr(window, 'text') else ''
        shown.append(text)
        scene = f'{name}, window {len(shown)}'
        window.grab().save(str(OUT / (re.sub(r'\W+', '-', scene) + '.png')))
        read(window, scene)
        jargon(text, scene)
        want = answers.pop(0) if answers else None
        buttons = {words_of(b): b for b in window.findChildren(QtWidgets.QAbstractButton)}
        timer.start(40)
        if want in buttons:
            buttons[want].click()
        else:
            if want is not None:
                findings.append({'scene': scene, 'problem': f'no "{want}" button', 'text': text[:200]})
            window.reject()

    timer = QtCore.QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(watch)
    timer.start(40)
    try:
        act()
        spin()
        ok = expect is None or bool(expect())
    except Exception:  # noqa: BLE001 - a crash is a finding
        ok = False
        findings.append({'scene': name, 'problem': 'crashed', 'text': traceback.format_exc()[-400:]})
    timer.stop()
    if not ok:
        findings.append({'scene': name, 'problem': 'did not end the way the user needs', 'text': (shown or ['no window came up'])[-1][:200]})
    if answers:
        findings.append({'scene': name, 'problem': 'expected more windows', 'text': str(answers)})
    scenes.append({'scene': name, 'ok': ok, 'windows': shown})


def run():
    from freecad.CADWiz.integrations.cadwiz_plugin import claude_app, codex_cli, install_setup as setup, runtime_control
    FreeCADGui.activateWorkbench('CADWizWorkbench') if 'CADWizWorkbench' in FreeCADGui.listWorkbenches() else None
    spin(1500)
    from freecad.CADWiz.integrations.cadwiz_plugin import addon
    dock = addon.show_panel()
    dock.resize(620, 900)
    spin(500)
    panel = next(w._cadwiz_panel for w in [dock.widget(), *dock.findChildren(QtWidgets.QWidget)] if hasattr(w, '_cadwiz_panel'))
    config = OUT / 'claude_desktop_config.json'
    setup.claude_config_paths = lambda: [config]
    opened = []

    class Desktop:
        @staticmethod
        def openUrl(url):
            opened.append(url.toString().replace('%20', ' '))
            return True
    real, QtGui.QDesktopServices = QtGui.QDesktopServices, Desktop
    panel.QtGui.QDesktopServices = Desktop
    app = {'takes_file': True, 'installed': True, 'closes': True, 'closed': 0}
    claude_app.takes_file = lambda *_a: app['takes_file']
    claude_app.installed = lambda: app['installed']

    def close(*_a):
        app['closed'] += 1
        return app['closes']
    claude_app.close = close
    codex_cli.find_command = lambda **_k: None

    def claude_has(entry):
        config.write_text(json.dumps({'mcpServers': {'cadwiz': entry, 'other': {'command': 'keep'}}} if entry else {}))
        for name in ('claude-undo.json', 'codex-undo.json'):
            (setup.data_dir() / name).unlink(missing_ok=True)
        opened.clear()
        app.update(takes_file=True, installed=True, closes=True, closed=0)

    def choose(app):
        panel.ai_choice.combo.setCurrentIndex(panel.ai_choice.keys.index(app))
        panel.refresh()

    def press():
        runtime_control.set_state(assistant_access=False)
        panel.refresh()
        panel.connect_button.click()

    def left():
        return json.loads(config.read_text() or '{}').get('mcpServers', {})

    def installer_opened():
        return any(u.endswith('CADWiz.mcpb') for u in opened)

    # A dark theme that is not dark proves nothing about reading in the dark
    FreeCADGui.getMainWindow().grab().save(str(OUT / 'whole-window.png'))
    probe = QtWidgets.QDialog(FreeCADGui.getMainWindow())
    probe.resize(80, 80)
    ground = probe.grab().toImage().pixelColor(40, 40)
    assert (ground.lightness() < 110) == ('Dark' in THEME), f'{THEME} was not applied: {ground.name()}'
    probe.deleteLater()

    # The panel's own pages, as they stand
    for index, button in enumerate(panel.page_buttons):
        panel.open_page(index)
        spin(250)
        panel.pages.currentWidget().grab().save(str(OUT / f'page-{index}.png'))
        for bar in [None, *panel.pages.currentWidget().findChildren(QtWidgets.QScrollArea)]:
            steps = range(0, bar.verticalScrollBar().maximum() + 300, 300) if bar else [0]
            for step in steps:
                if bar:
                    bar.verticalScrollBar().setValue(step)
                    spin(20)
                read(panel.pages.currentWidget(), 'page ' + words_of(button))
    panel.open_page(0)

    choose('claude')
    claude_has(None)
    play('Claude, new computer', press, ['Yes'], installer_opened)
    for old in OLD:
        claude_has({'command': r'C:\Program Files\FreeCAD 1.1\bin\python.exe', 'args': [old]})
        play('Claude, older CADWiz ' + old.rsplit('\\', 1)[1], press, ['Continue'],
             lambda: app['closed'] == 1 and installer_opened() and left() == {'other': {'command': 'keep'}})
        play('Undo puts the old one back', panel.undo_connection, ['OK'], lambda: 'cadwiz' in left())
    stranger = {'command': 'node', 'args': [r'C:\other\thing.js']}
    claude_has(stranger)
    play('Claude, a stranger has the name, user cancels', press, ['Cancel'],
         lambda: left()['cadwiz'] == stranger and not opened and not app['closed'])
    claude_has(stranger)
    play('Claude, a stranger has the name, user replaces it', press, ['Continue'],
         lambda: 'cadwiz' not in left() and installer_opened())
    claude_has(None)
    app.update(takes_file=False, installed=False)
    play('Claude is not on this computer', press, ['Get Claude'], lambda: opened == ['https://claude.ai/download'])
    claude_has(None)
    app.update(takes_file=False)
    play('Windows does not link the file to Claude', press, ['Yes', 'Show the file'],
         lambda: len(opened) == 1 and opened[0].endswith('Add to Claude')
         and (setup.data_dir() / 'Add to Claude/CADWiz.mcpb').is_file())
    claude_has({'command': 'python', 'args': [OLD[0]]})
    app.update(closes=False)
    play('Claude could not be closed', press, ['Continue', 'OK'], lambda: installer_opened() and 'cadwiz' not in left())
    claude_has(None)
    choose('codex_cli')
    play('Codex app user picked the terminal version', press, ['Use the Codex app', 'Yes', 'OK'],
         lambda: panel.prefs.ai_app == 'chatgpt' and setup.config_path().is_file()
         and panel.ai_choice.combo.currentText() == 'Codex app')
    play('Codex, already connected', press, ['OK'])
    play('Undo Codex', panel.undo_connection, ['OK'])
    QtGui.QDesktopServices = real
    keeps_unsaved_work(panel)
    no_false_alarm(panel)


def keeps_unsaved_work(panel):
    """A person changes the model by hand, does not save, then the AI changes something else."""
    import inspect
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from native_fixtures import plate
    session = panel.session()
    code = 'import FreeCAD as A, Part, Sketcher\n' + inspect.getsource(plate).replace('d=A.newDocument(name)', 'd=doc') + '\nplate()'
    made = session.call('build_model', {'new_document': 'Unsaved', 'code': code})
    ok, notes = bool(made.get('success')), []
    for turn, width in ((1, 45), (2, 47)):
        doc = FreeCAD.ActiveDocument
        doc.openTransaction('by hand')
        doc.Params.set(doc.Params.getCellFromAlias('Thickness'), f'{6 + turn} mm')
        doc.addObject('App::TextDocument', f'ByHand{turn}')
        doc.recompute()
        doc.commitTransaction()
        done = session.call('edit_object', {'parameters': {'Params.Width': f'{width} mm'}})
        doc = FreeCAD.ActiveDocument
        kept = {'edited': bool(done.get('success')), 'width': float(doc.Params.Width) == width,
                'thickness set by hand': float(doc.Params.Thickness) == 6 + turn,
                'object made by hand': doc.getObject(f'ByHand{turn}') is not None}
        notes.append(kept)
        ok = ok and all(kept.values())
    scenes.append({'scene': 'unsaved work survives an AI edit', 'ok': ok, 'windows': notes})
    if not ok:
        findings.append({'scene': 'unsaved work survives an AI edit', 'problem': "the user's own work was lost", 'text': str(notes)})


def no_false_alarm(panel):
    """FreeCAD calls a model modified after CADWiz's own save, and when a part is only hidden."""
    from freecad.CADWiz.integrations.cadwiz_plugin.session import PluginSession  # noqa: F401 - must import here
    session, notes = panel.session(), {}
    doc = FreeCAD.newDocument('Alarm')
    box = doc.addObject('Part::Box', 'Box')
    doc.addObject('Spreadsheet::Sheet', 'Params').set('A1', '5')
    doc.recompute()
    doc.saveAs(str(OUT / 'Alarm.FCStd'))
    view = FreeCADGui.getDocument(doc.Name)

    def says(name, want):
        spin(20)
        got = session._has_unsaved_work(doc)
        notes[name] = got == want
    says('after CADWiz saves', False)
    notes['FreeCAD itself says modified'] = bool(view.Modified)
    box.ViewObject.Visibility = False
    says('part hidden', False)
    view.activeView().viewTop()
    doc.recompute(None, True)
    says('turned and recalculated', False)
    for name, change in (('colour', lambda: setattr(box.ViewObject, 'ShapeColor', (1., 0., 0.))),
                         ('name', lambda: setattr(box, 'Label', 'Mine')),
                         ('size', lambda: setattr(box, 'Length', 33)),
                         ('sheet', lambda: doc.Params.set('A1', '6')),
                         ('new object', lambda: doc.addObject('App::TextDocument', 'Note'))):
        change()
        doc.recompute()
        says(name + ' changed', True)
        doc.save()
        says(name + ' saved', False)
    FreeCAD.closeDocument(doc.Name)
    ok = all(notes.values())
    scenes.append({'scene': 'only real changes count as unsaved work', 'ok': ok, 'windows': [notes]})
    if not ok:
        findings.append({'scene': 'only real changes count as unsaved work', 'problem': 'wrong answer', 'text': str([k for k, v in notes.items() if not v])})


def main():
    try:
        run()
    except Exception:  # noqa: BLE001
        findings.append({'scene': 'the simulation itself', 'problem': 'crashed', 'text': traceback.format_exc()[-1500:]})
    unique = {json.dumps([f['scene'], f['problem'], f['text']]): f for f in findings}
    findings[:] = list(unique.values())
    report = {'theme': THEME, 'passed': not findings, 'scenes': scenes, 'findings': findings}
    (OUT / 'report.json').write_text(json.dumps(report, indent=1))
    sys.stdout.flush()
    os._exit(0 if not findings else 1)


QtCore.QTimer.singleShot(3000, main)
