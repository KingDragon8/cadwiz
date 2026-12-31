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
import faulthandler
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


def note(*words):
    """Where it was, and where it stands if one step takes minutes."""
    with (OUT / 'progress.txt').open('a', encoding='utf-8') as file:
        print(*words, file=file)
    faulthandler.cancel_dump_traceback_later()
    faulthandler.dump_traceback_later(90, file=_stuck)


_stuck = (OUT / 'stuck.txt').open('w', encoding='utf-8')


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


def fits(panel, scene, margin=12):
    """Nothing runs off the right, nothing touches the left edge, no button is narrower than its words."""
    content = panel.content
    for w in content.findChildren(QtWidgets.QWidget):
        words = isinstance(w, (QtWidgets.QLabel, QtWidgets.QAbstractButton, QtWidgets.QComboBox, QtWidgets.QAbstractSpinBox, QtWidgets.QLineEdit))
        if not words or w.window() is not content.window() or not w.isVisible() or not w.width() or w.objectName().startswith('qt_') or isinstance(w.parent(), (QtWidgets.QAbstractSpinBox, QtWidgets.QTabBar, QtWidgets.QComboBox)):
            continue
        text = (w.text() if hasattr(w, 'text') else w.currentText() if hasattr(w, 'currentText') else '').replace('\n', ' ')[:80]
        left = w.mapTo(content, QtCore.QPoint(0, 0)).x()
        problem = ''
        if left + w.width() > content.width() - margin + 1:
            problem = f'runs off the right by {left + w.width() - content.width() + margin}'
        elif left < margin - 4:
            problem = f'{left} px from the left edge'
        elif isinstance(w, QtWidgets.QPushButton) and w.width() < w.fontMetrics().horizontalAdvance(max(w.text().replace('&&', '&').split('\n'), key=len)) + 4:
            problem = f'button is {w.width()} wide, narrower than its words, {w.fontMetrics().horizontalAdvance(max(w.text().splitlines(), key=len))}'
        elif isinstance(w, QtWidgets.QLabel) and w.text() and '<' not in w.text() and w.height() + 2 < (w.heightForWidth(w.width()) if w.wordWrap() else w.fontMetrics().height()):
            problem = 'words are cut off at the bottom'
        parent = w.parentWidget()
        while not problem and parent is not None and parent is not content:
            x = w.mapTo(parent, QtCore.QPoint(0, 0)).x()
            if x + w.width() > parent.width() + 1:
                problem = f'cut off by its own box, {x + w.width() - parent.width()} px'
            parent = parent.parentWidget()
        if problem:
            findings.append({'scene': scene, 'problem': problem, 'text': text or type(w).__name__})


def lists_can_be_read(panel):
    """Open every drop-down list and read each choice: the plain ones and the one under the mouse."""
    for index in range(len(panel.page_buttons)):
        panel.open_page(index)
        spin(100)
        for combo in panel.content.findChildren(QtWidgets.QComboBox):
            if not combo.isVisible() or combo.count() < 2:
                continue
            combo.showPopup()
            spin(250)
            view = combo.view()
            popup = view.window()
            image = popup.grab().toImage()
            name = combo.objectName() or 'list'
            rows_read = 0
            image.save(str(OUT / f'list-{index}-{name}.png'))
            for row in range(combo.count()):
                place = view.visualRect(combo.model().index(row, combo.modelColumn())).intersected(view.viewport().rect())
                if place.height() < 10:
                    continue            # scrolled out of sight
                rows_read += 1
                place.translate(view.viewport().mapTo(popup, QtCore.QPoint(0, 0)))
                value = contrast_of(image.copy(place.adjusted(12, 4, -12, -4)))
                if value is not None and value < MIN_CONTRAST:
                    findings.append({'scene': 'drop-down list ' + name, 'problem': 'choice cannot be read', 'contrast': round(value, 2), 'text': combo.itemText(row)})
            if not rows_read:
                findings.append({'scene': 'drop-down list ' + name, 'problem': 'no choice could be read', 'text': ''})
            combo.hidePopup()
            spin(50)
    scenes.append({'scene': 'every drop-down list opened and read', 'ok': True, 'windows': []})


def too_wide(page):
    """What makes a page wider than the panel: the innermost widgets that insist on it."""
    names = []
    for area in page.findChildren(QtWidgets.QScrollArea):
        inner, room = area.widget(), area.viewport().width()
        if inner is None or not area.isVisible() or inner.width() <= room + 1:
            continue
        wide = [w for w in inner.findChildren(QtWidgets.QWidget) if w.isVisible()
                and max(w.minimumWidth(), w.minimumSizeHint().width()) + w.mapTo(inner, QtCore.QPoint(0, 0)).x() > room]
        for w in wide:
            if not any(w is not other and w.isAncestorOf(other) for other in wide):
                names.append(f'{type(w).__name__} {w.objectName() or getattr(w, "text", lambda: "")()} needs {max(w.minimumWidth(), w.minimumSizeHint().width())}')
        if not wide:
            rows = [(layout.minimumSize().width(), type(layout).__name__, ' '.join(words_of(x) for x in layout.parentWidget().findChildren(QtWidgets.QLabel))[:60])
                    for layout in inner.findChildren(QtWidgets.QLayout) if layout.parentWidget() and layout.minimumSize().width() > room - 40]
            names += [str(x) for x in sorted(rows, reverse=True)[:6]]
    return names


def looks_right(panel, dock):
    """Every page at the narrowest and at ordinary widths (FM-12, FM-13)."""
    window = FreeCADGui.getMainWindow()
    mark = panel.content.findChild(QtWidgets.QLabel, 'CADWiz_Wordmark')
    if mark.font().pixelSize() < 24:
        findings.append({'scene': 'top of the panel', 'problem': 'the name is smaller than designed', 'text': str(mark.font().pixelSize())})
    for width in (300, 480, 640):
        window.resizeDocks([dock], [width], QtCore.Qt.Horizontal)
        spin(400)
        for index, button in enumerate(panel.page_buttons):
            panel.open_page(index)
            panel.refresh()
            spin(250)
            real = panel.content.width()
            panel.content.grab().save(str(OUT / f'look-{real}-{index}.png'))
            fits(panel, f'{words_of(button)}, {real} px wide')
            for name in too_wide(panel.pages.currentWidget()):
                findings.insert(0, {'scene': f'{words_of(button)}, {real} px wide', 'problem': 'wider than the panel', 'text': name})
            press_me = panel.connect_button
            if index and not (press_me.isVisible() and press_me.visibleRegion().boundingRect().size() == press_me.size()):
                findings.append({'scene': f'{words_of(button)}, {real} px wide', 'problem': 'the main button is not in full view', 'text': words_of(press_me)})
            if index == 0:              # it opens at its beginning, and its first words are whole (FM-15)
                for w in (panel.content.findChild(QtWidgets.QPushButton, 'CADWiz_Working_File'), panel.communication_title):
                    if w is panel.communication_title and panel.full_scroll.viewport().height() < 260:
                        continue                # a very short screen shows only the buttons above it
                    if w.visibleRegion().boundingRect().height() < w.height():
                        findings.append({'scene': f'Creating, {real} px wide', 'problem': 'the top of the page is cut off', 'text': words_of(w)})
                guide = panel.communication_guidance
                if guide.isVisible() and panel.full_scroll.viewport().height() > 320 and (guide.verticalScrollBar().value() or guide.visibleRegion().boundingRect().top() > 0):
                    findings.append({'scene': f'Creating, {real} px wide', 'problem': 'the first line on the screen is cut off', 'text': guide.toPlainText()[:80]})
            if index == 4:
                panel.setup.help_box.show()
                spin(150)
                fits(panel, f'Troubleshooting, {real} px wide')
                panel.setup.help_box.hide()
            bars = [b for b in panel.content.findChildren(QtWidgets.QScrollBar) if b.isVisible() and b.orientation() == QtCore.Qt.Vertical and b.maximum() > 0 and not panel.header_widget.isAncestorOf(b)]
            if index and len(bars) > 1:
                findings.append({'scene': f'{words_of(button)}, {real} px wide', 'problem': 'two scroll bars side by side', 'text': str(len(bars))})
    scenes.append({'scene': 'every page at three widths', 'ok': True, 'windows': []})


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
    note('played', name)


def run():
    # Windows' own file windows cannot be read or closed from here
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    os.startfile = lambda *_a, **_k: None
    from freecad.CADWiz.integrations.cadwiz_plugin import ai_here, claude_app, codex_app, codex_cli, connection_control, install_setup as setup, runtime_control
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
    codex = {'link': True, 'running': True, 'closes': True, 'closed': 0, 'connected': False, 'settings_when_closed': None}
    codex_app.takes_link = lambda: codex['link']
    codex_app.on_this_system = lambda: True
    codex_app.running = lambda: codex['running']
    connection_control.reconnect = lambda _app: codex['connected']

    def close_codex():
        codex['closed'] += 1
        codex['settings_when_closed'] = setup.codex_has(setup.runtime())
        return codex['closes']
    codex_app.close = close_codex
    here = {}
    ai_here.look = lambda: dict(here)

    def codex_is(**state):
        setup.config_path().unlink(missing_ok=True)
        (setup.data_dir() / 'codex-undo.json').unlink(missing_ok=True)
        opened.clear()
        codex.update({'link': True, 'running': True, 'closes': True, 'closed': 0, 'connected': False, 'settings_when_closed': None}, **state)

    def codex_new_chat():
        return len(opened) == 1 and opened[0].startswith('codex://threads/new?prompt=') and setup.codex_has(setup.runtime())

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

    panel.prefs.project_folder = r'C:\\Users\\Somebody\\Documents\\CADWiz Projects\\A folder with a long name'.replace('\\\\', '\\')
    lists_can_be_read(panel)
    looks_right(panel, dock)
    panel.prefs.project_folder = ''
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
    codex_is()
    play('Codex app user picked the terminal version', press, ['Use the Codex app', 'Continue'],
         lambda: panel.prefs.ai_app == 'chatgpt' and codex_new_chat() and panel.ai_choice.combo.currentText() == 'Codex app')
    codex_is()
    play('Codex is open: CADWiz restarts it', press, ['Continue'],
         lambda: codex['closed'] == 1 and codex['settings_when_closed'] is False and codex_new_chat() and panel.connector.app == 'chatgpt')
    opened.clear()
    play('Codex has the settings but was not restarted', press, ['Continue'], lambda: codex['closed'] == 2 and codex_new_chat())
    codex.update(connected=True)
    opened.clear()
    play('Codex, already connected', press, [], lambda: codex['closed'] == 2 and opened[:1] == [codex_app.NEW_CHAT.replace('%20', ' ')])
    codex_is(running=False)
    play('Codex is not open', press, ['Continue'], lambda: codex['closed'] == 0 and codex_new_chat())
    codex_is()
    play('Codex, user cancels', press, ['Cancel'], lambda: codex['closed'] == 0 and not opened and not setup.config_path().exists())
    codex_is(running=False, link=False)
    play('Codex is not on this computer', press, ['Get Codex'], lambda: len(opened) == 1 and opened[0].startswith('https://') and not setup.config_path().exists())
    codex_is(link=False)
    play('Codex cannot be opened by CADWiz', press, ['Continue', 'OK'], lambda: codex['closed'] == 1 and not opened and setup.codex_has(setup.runtime()))
    codex_is(closes=False)
    play('Codex could not be closed', press, ['Continue', 'OK'], lambda: setup.codex_has(setup.runtime()))
    # The page finds the AI apps itself and puts the open one first
    page = panel.free_ai
    for name, apps, words, first in (
            ('only Codex, open', {'chatgpt': 'open'}, 'Codex is open', 'chatgpt'),
            ('both, Codex open', {'claude': 'here', 'chatgpt': 'open'}, 'Codex is open', 'chatgpt'),
            ('both open', {'claude': 'open', 'chatgpt': 'open'}, 'both open', 'claude'),
            ('only Claude, not open', {'claude': 'here'}, 'You have Claude', 'claude'),
            ('none', {}, '', None)):
        here.clear()
        here.update(apps)
        page.watch.found, page.watch._at = dict(apps), 1e12
        panel.open_page(0)
        panel.open_page(3)
        page.page.setCurrentIndex(0)
        panel.refresh()
        spin(300)
        shown = sorted((b for b in page.quick_buttons.values() if b.isVisible()), key=lambda b: b.y())
        ok = ([b.objectName().rsplit('_', 1)[1] for b in shown][:1] == ([first] if first else []) and len(shown) == len(apps)
              and page.quick.isVisible() == bool(apps) and panel.connect_button.isVisible() != bool(apps) and all(b.visibleRegion().boundingRect().size() == b.size() for b in shown) and (not apps or words in page.quick_text.text()))
        scenes.append({'scene': 'AI apps found: ' + name, 'ok': ok, 'windows': [page.quick_text.text()]})
        if not ok:
            findings.append({'scene': 'AI apps found: ' + name, 'problem': 'wrong app offered', 'text': page.quick_text.text()})
        panel.content.grab().save(str(OUT / ('found-' + re.sub(r'\W+', '-', name) + '.png')))
        read(page.page, 'AI apps found: ' + name)
        fits(panel, 'AI apps found: ' + name)
    here.update({'claude': 'here', 'chatgpt': 'open'})
    page.watch.found = dict(here)
    page.refresh()
    codex_is()
    choose('claude')
    runtime_control.set_state(assistant_access=False)
    play('One press on Connect to Codex', page.quick_buttons['chatgpt'].click, ['Continue'],
         lambda: codex['closed'] == 1 and codex_new_chat() and panel.prefs.ai_app == 'chatgpt')
    # As it is on a person's first evening: the AI connection still off, both apps open
    runtime_control.set_state(assistant_access=False)
    page.watch.found = {'claude': 'open', 'chatgpt': 'open'}
    panel.open_page(0)
    panel.open_page(3)
    panel.refresh()
    spin(300)
    ok = not panel.header_details_toggle.isChecked() and page.quick_buttons['chatgpt'].isVisible() and page.page.currentIndex() == 0
    panel.content.grab().save(str(OUT / 'found-connection-off.png'))
    scenes.append({'scene': 'the button is in sight while the connection is off', 'ok': ok, 'windows': []})
    if not ok:
        findings.append({'scene': 'the button is in sight while the connection is off', 'problem': 'hidden or crowded out', 'text': ''})
    # The one-app page must not keep the long page's height
    page.choose('chatgpt', persist=False)
    page.refresh()
    spin(300)
    parts = sorted((w for w in page.stack.currentWidget().children() if isinstance(w, QtWidgets.QWidget) and w.isVisible()), key=lambda w: w.y())
    gap = max(b.y() - a.geometry().bottom() for a, b in zip(parts, parts[1:]))
    if gap > 40:
        findings.append({'scene': 'set up the Codex app', 'problem': 'blank gaps', 'text': f'{gap} px too tall'})
    page.page.grab().save(str(OUT / 'one-app.png'))
    # The CADWiz icon brings the last AI app along, once one has been connected
    from freecad.CADWiz.integrations.cadwiz_plugin import connect_claude
    started, real_connector = [], connect_claude.Connector

    class Started:
        busy, words, stage, app = True, 'Opening', 'opening', 'chatgpt'

        def __init__(self, app):
            started.append(app)

        def poll(self, _connected):
            return 'opening'

        def cancel(self):
            pass
    connect_claude.Connector = Started
    for name, app_seen, access, choice, expected in (
            ('never connected', '', True, 'beside', []), ('connected before', 'chatgpt', True, 'beside', ['chatgpt']),
            ('connection turned off', 'chatgpt', False, 'beside', []), ('user said only FreeCAD', 'chatgpt', True, 'no', [])):
        started.clear()
        panel.connector = None
        page.recorded, panel.prefs.ai_beside = app_seen, choice
        runtime_control.set_state(assistant_access=access)
        panel.open_my_ai()
        ok = started == expected
        scenes.append({'scene': 'the icon opens my AI: ' + name, 'ok': ok, 'windows': []})
        if not ok:
            findings.append({'scene': 'the icon opens my AI: ' + name, 'problem': 'wrong app started', 'text': str(started)})
    connect_claude.Connector, panel.connector, panel.prefs.ai_beside = real_connector, None, 'beside'
    page.recorded = ''
    codex_is()
    choose('auto')
    play('No app chosen: CADWiz takes the open one', press, ['Continue'], lambda: codex_new_chat() and panel.prefs.ai_app == 'chatgpt')
    panel.open_page(0)
    play('Undo Codex', panel.undo_connection, ['OK'])
    print_file = OUT / 'part.3mf'
    print_file.write_bytes(b'')
    panel.printing.last_export = str(print_file)
    for linked in (False, True):
        opened.clear()
        app.update(takes_file=linked)
        play('Open in slicer, ' + ('an app is linked' if linked else 'no app is linked'), panel.printing.open_in_slicer, [],
             lambda linked=linked: bool(opened) == linked and ("doesn't know" in panel.printing.export_result.text()) != linked)
    panel.printing.last_export = ''
    keeps_unsaved_work(panel)
    no_false_alarm(panel)
    if not os.environ.get('CADWIZ_SIM_QUICK'):
        press_everything(panel)
    QtGui.QDesktopServices = real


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


def press_everything(panel):
    """Every button, box and choice on every page, with no model and with one, the way a curious
    person would. Each window that comes up is read, then closed. Nothing may crash, print an
    error, or leave the panel broken; web pages, email and the internet are recorded, not used."""
    import subprocess
    import urllib.request
    import webbrowser
    web, errors = [], []

    def offline(*_a, **_k):
        raise OSError('no internet in this simulation')
    webbrowser.open = lambda url, *_a, **_k: web.append(url) or True
    urllib.request.urlopen = offline
    old_hook, sys.excepthook = sys.excepthook, lambda kind, value, trace: errors.append(''.join(traceback.format_exception(kind, value, trace))[-500:])
    real_popen = subprocess.Popen
    skip = {'CADWiz_Disable', 'CADWiz_Collapse', 'CADWiz_Pop_Out'}
    pressed = set()

    def controls():
        kinds = (QtWidgets.QPushButton, QtWidgets.QCheckBox, QtWidgets.QComboBox)
        found = [w for kind in kinds for w in panel.content.findChildren(kind)]
        return [w for w in found if w.isVisible() and w.isEnabled() and w.objectName() not in skip and not w.objectName().startswith('CADWiz_Page_')]

    def close_windows():
        # Windows that do not stop the program are read and closed as well
        for window in QtWidgets.QApplication.topLevelWidgets():
            if isinstance(window, QtWidgets.QDialog) and window.isVisible() and not window.isModal() and panel.content.isAncestorOf(window):
                if not getattr(window, 'seen_by_simulation', False):
                    window.seen_by_simulation = True
                    read(window, 'window after ' + state['now'])
                    state['windows'] += 1
                    window.grab().save(str(OUT / (re.sub(r'\W+', '-', 'press ' + state['now'])[:90] + '.png')))
                window.close()
        for _ in range(12):
            window = QtWidgets.QApplication.activeModalWidget()
            if window is None:
                return
            if not getattr(window, 'seen_by_simulation', False):
                window.seen_by_simulation = True
                text = ' '.join(words_of(x) for x in window.findChildren(QtWidgets.QLabel))
                if not isinstance(window, (QtWidgets.QFileDialog, QtWidgets.QInputDialog)):
                    read(window, 'window after ' + state['now'])
                    if 'Manual_Connection' not in state['now']:     # for people who asked for the technical settings
                        jargon(text, 'window after ' + state['now'])
                state['windows'] += 1
                window.grab().save(str(OUT / (re.sub(r'\W+', '-', 'press ' + state['now'])[:90] + '.png')))
            window.reject() if hasattr(window, 'reject') else window.close()
            spin(30)

    state = {'now': '', 'windows': 0}
    timer = QtCore.QTimer()
    timer.setInterval(120)
    timer.timeout.connect(close_windows)
    timer.start()
    choices = [c for c in panel.free_ai.stack.box.findChildren(QtWidgets.QPushButton) if c.objectName().startswith('CADWiz_AIWiz_Choose_')]
    for model in ('no model', 'a model'):
        if model == 'a model':
            doc = FreeCAD.newDocument('Everything')
            doc.addObject('Part::Box', 'Box')
            doc.recompute()
            doc.saveAs(str(OUT / 'Everything.FCStd'))
            spin(1500)
        places = [(i, None) for i in range(len(panel.page_buttons))] + [(3, c) for c in choices] + [(3, 'management'), (4, 'troubleshooting')]
        for index, extra in places:
            def arrive(index=index, extra=extra):
                panel.open_page(index)
                if index == 3:
                    panel.free_ai.page.setCurrentIndex(1 if extra == 'management' else 0)
                    panel.free_ai.stack.setCurrentIndex(0)
                    if hasattr(extra, 'click'):
                        extra.click()
                if index == 4:
                    panel.setup.help_box.setVisible(extra == 'troubleshooting')
                panel.refresh()
                spin(60)
            arrive()
            place = words_of(panel.page_buttons[index]) + (' / ' + (words_of(extra) if hasattr(extra, 'click') else extra) if extra else '')
            fits(panel, f'{place}, {model}')
            for control in controls():
                label = control.objectName() or (words_of(control) if hasattr(control, 'text') else 'list')
                if (model, place, label) in pressed:
                    continue
                pressed.add((model, place, label))
                state['now'] = f'{model}, {place}: {label}'
                note('press', state['now'])
                errors.clear()
                try:
                    arrive()
                    if not control.isVisible():
                        continue
                    if isinstance(control, QtWidgets.QComboBox):
                        start = control.currentIndex()
                        for i in range(control.count()):
                            control.setCurrentIndex(i)
                            spin(30)
                            panel.refresh()
                        control.setCurrentIndex(start)
                    else:
                        control.click()
                        spin(150)
                        panel.refresh()
                    spin(40)
                except RuntimeError as error:
                    if 'already deleted' not in str(error):
                        errors.append(str(error))
                except Exception:  # noqa: BLE001 - a crash is a finding
                    errors.append(traceback.format_exc()[-500:])
                close_windows()
                for error in errors:
                    findings.append({'scene': state['now'], 'problem': 'crashed', 'text': error})
        spin(200)
    # What only changes the shape of the panel, and back again
    for turn, back in ((panel.host.collapse, panel.host.expand), (panel.host.toggle_floating, panel.host.toggle_floating)):
        turn()
        spin(400)
        panel.content.grab().save(str(OUT / f'shape-{turn.__name__}.png'))
        back()
        spin(600)
        panel.open_page(3)
        spin(200)
        fits(panel, f'after {turn.__name__} and back')
    timer.stop()
    sys.excepthook = old_hook
    subprocess.Popen = real_popen
    scenes.append({'scene': 'press everything', 'ok': True, 'windows': [f'{len(pressed)} controls, {state["windows"]} windows, {len(web)} web pages']})
    print('PRESSED', len(pressed), 'controls;', state['windows'], 'windows read')


def main():
    try:
        run()
    except Exception:  # noqa: BLE001
        findings.append({'scene': 'the simulation itself', 'problem': 'crashed', 'text': traceback.format_exc()[-1500:]})
    unique = {json.dumps([f['scene'], f['problem'], f['text']]): f for f in findings}
    findings[:] = list(unique.values())
    report = {'theme': THEME, 'passed': not findings, 'scenes': scenes, 'findings': findings}
    (OUT / 'report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    sys.stdout.flush()
    os._exit(0 if not findings else 1)


QtCore.QTimer.singleShot(3000, main)
