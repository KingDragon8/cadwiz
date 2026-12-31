# SPDX-License-Identifier: LGPL-2.1-or-later
"""First-run navigation and explicit AI setup. Never activates a provider route."""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from .install_setup import atomic_write


def desktop_route(app, platform=None):
    platform = platform or sys.platform
    if app == 'claude':
        return ('Claude Desktop', 'https://claude.ai/download', True)
    if app == 'codex_cli' or platform == 'linux':
        return ('Codex in a terminal', 'https://developers.openai.com/codex/cli/', True)
    return ('Codex app', 'https://developers.openai.com/codex/app/', True)


def connected_apps(bridge):
    if bridge is None or not hasattr(bridge, 'connected_to'):
        return []
    return [name for key, name in (('claude', 'Claude Desktop'), ('chatgpt', 'Codex app'), ('codex_cli', 'Codex in a terminal'))
            if bridge.connected_to(key)]


def landing_tab(bridge=None):
    """Management once something is connected; until then, the page with the button to press."""
    return 1 if connected_apps(bridge) else 0


def last_connected(path: Path) -> str:
    """The AI app that last checked in on this computer, or ''. Only ever set by a real connection."""
    try:
        record = json.loads(path.read_text(encoding='utf-8'))
        app = record.get('app') if record.get('schema') == 1 and record.get('connection_seen') is True else ''
        return app if app in ('claude', 'chatgpt') else ''
    except (OSError, ValueError, AttributeError):
        return ''


class Pages:
    """One page in sight, and only its own height. Qt's stack gives every page the longest one's height, as blank gaps."""

    def __init__(self, qt, parent):
        self.box = qt.QWidget(parent)
        self.column = qt.QVBoxLayout(self.box)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.pages, self.index = [], 0

    def add(self, page):
        self.column.addWidget(page)
        page.setVisible(len(self.pages) == self.index)
        self.pages.append(page)

    def currentIndex(self):  # noqa: N802 - named as in Qt
        return self.index

    def currentWidget(self):  # noqa: N802
        return self.pages[self.index]

    def setCurrentIndex(self, index):  # noqa: N802
        self.index = index
        for number, page in enumerate(self.pages):
            page.setVisible(number == index)


class AIWizPage:
    def __init__(self, panel):
        from . import ai_here
        from .free_ai import FreeAIPage
        from .session import plugin_data_dir
        self.panel = panel
        self.record = plugin_data_dir() / 'aiwiz-onboarding.json'
        self.recorded = last_connected(self.record)
        qt = panel.QtWidgets
        self.page = qt.QTabWidget(panel.full)
        self.page.setObjectName('CADWiz_AIWiz')
        # Tabs and boxes take the panel's look (style_sheet), whatever FreeCAD's theme is.
        self.page.setStyleSheet('QPushButton {padding: 6px 12px; min-height: 24px; border-radius: 7px; '
                                'border: 1px solid #a8bfd8; background: #edf4fc; color: #174a78;} '
                                'QPushButton:hover {background: #dceaf9;} '
                                'QPushButton:focus {border: 2px solid #175fa8;}')
        scroll = qt.QScrollArea(self.page)
        scroll.setWidgetResizable(True)
        inner = qt.QWidget(scroll)
        column = qt.QVBoxLayout(inner)
        column.setContentsMargins(12, 12, 12, 12)
        column.setSpacing(12)
        scroll.setWidget(inner)
        self.page.addTab(scroll, 'Connect your AI')
        self.scroll = scroll
        # What is on this computer comes first: one press, no choosing between names.
        self.quick = qt.QGroupBox('Found on this computer', inner)
        self.quick.setObjectName('CADWiz_AIWiz_Found')
        quick = qt.QVBoxLayout(self.quick)
        self.quick_text = self.label(quick, '')
        self.quick_buttons = {}
        for key in ('claude', 'chatgpt'):
            button = qt.QPushButton('Connect to ' + ai_here.NAMES[key], self.quick)
            button.setObjectName('CADWiz_AIWiz_Quick_' + key)
            button.setMinimumHeight(40)
            button.clicked.connect(lambda _checked=False, route=key: self.quick_connect(route))
            quick.addWidget(button)
            self.quick_buttons[key] = button
        self.quick_order = None
        self.quick.hide()
        column.addWidget(self.quick)
        self.status = self.label(column, 'Choose your AI. We’ll guide you through the rest.', heading=True)
        self.watch = ai_here.Watch()
        self.stack = Pages(qt, inner)
        column.addWidget(self.stack.box)
        choices = qt.QWidget(self.stack.box)
        rows = qt.QVBoxLayout(choices)
        self.stack.add(choices)
        for key, title, description, button in (
            ('claude', 'Claude', 'Use Claude Desktop with your account.', 'Set up Claude'),
            ('chatgpt', 'Codex app (OpenAI)', 'Most people choose this one. The Codex app has its own window.', 'Set up the Codex app'),
            ('codex_cli', 'Codex in a terminal (advanced)', 'Only if you type commands to Codex in a terminal window. This is a separate program from the Codex app.', 'Set up Codex in a terminal'),
            ('free', 'Free AIWiz', 'Explore providers and check API access. Direct CAD requests are not enabled yet.', 'Explore free AI'),
            ('other', 'Other AI', 'Gemini, Grok or another AI: check current support before connecting.', 'Choose my AI'),
        ):
            group = qt.QGroupBox(title, choices)
            layout = qt.QVBoxLayout(group)
            self.label(layout, description)
            action = qt.QPushButton(button, group)
            action.setMinimumHeight(34)
            action.setObjectName('CADWiz_AIWiz_Choose_' + key)
            action.clicked.connect(lambda _checked=False, route=key: self.choose(route))
            layout.addWidget(action)
            rows.addWidget(group)
        detail = qt.QWidget(self.stack.box)
        self.details = qt.QVBoxLayout(detail)
        self.stack.add(detail)
        back = qt.QPushButton('Back to AI choices', detail)
        back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.details.addWidget(back)
        self.detail_title = self.label(self.details, '', heading=True)
        self.detail_text = self.label(self.details, '')
        self.connect = qt.QPushButton('Connect', detail)
        self.connect.clicked.connect(self.connect_chosen)
        self.details.addWidget(self.connect)
        self.download = qt.QPushButton('Get the desktop app', detail)
        self.download.clicked.connect(self.open_download)
        self.details.addWidget(self.download)
        self.other = qt.QComboBox(detail)
        self.other.addItems(['Gemini', 'Grok', 'DeepSeek', 'Qwen', 'Mistral', 'Another AI'])
        self.other.currentTextChanged.connect(self.explain_other)
        self.details.addWidget(self.other)
        self.support = self.label(self.details, '')
        self.label(column, 'Your project stays open. Sign-in and account permissions are yours to approve. '
                   'Files and Cura require separate tools; an AI connection alone does not control them.')
        later = qt.QPushButton('Set up later', inner)
        later.clicked.connect(lambda: panel.open_page(0))
        column.addWidget(later)
        column.addStretch(1)
        self.management = FreeAIPage(panel)
        self.page.addTab(self.management.page, 'AI Wiz Management')
        self.page.setCurrentIndex(landing_tab(panel.bridge()))
        self.route = getattr(panel.prefs, 'ai_setup_route', '') or getattr(panel.prefs, 'ai_app', 'claude')
        self.cli_result = None
        self.cli_checked = 0.0
        if self.route in ('claude', 'chatgpt', 'codex_cli', 'free', 'other'):
            self.choose(self.route, persist=False)

    def label(self, layout, text, heading=False):
        label = self.panel.QtWidgets.QLabel(text)
        label.setWordWrap(True)
        if heading:
            label.setStyleSheet('font-size: 19px; font-weight: 700; color: #174a78;')
        layout.addWidget(label)
        return label

    def choose(self, route, persist=True):
        self.route = route
        if persist:
            self.panel.prefs.ai_setup_route = route
            self.panel.save_preferences()
        if route == 'free':
            self.page.setCurrentIndex(1)
            self.management.refresh()
            return
        if persist and route in ('claude', 'chatgpt', 'codex_cli'):
            from .setup_panel import select_app
            select_app(self.panel, route)
        self.stack.setCurrentIndex(1)
        desktop = route in ('claude', 'chatgpt', 'codex_cli')
        self.download.setVisible(desktop)
        self.connect.setVisible(desktop)
        self.other.setVisible(not desktop)
        self.support.setVisible(not desktop)
        if desktop:
            if route == 'codex_cli':
                self.check_cli()
            name, _url, supported = desktop_route(route)
            self.detail_title.setText('Let’s set up ' + name)
            from . import claude_app, codex_app
            here = route == 'claude' and sys.platform in ('win32', 'darwin') and claude_app.installed()
            self.download.setVisible(not here)
            steps = [*([] if here else ['If you don’t have ' + name + ' yet, get it with the button below.']),
                     'Open ' + name + ' and sign in to your own account.',
                     *(['Press Connect Codex app, then Continue. CADWiz restarts Codex for you.',
                        'Codex opens on a new chat with a question typed in. Press Enter.'] if route == 'chatgpt' and codex_app.on_this_system() else
                       ['Press Connect ' + name + ' and approve the setup.', 'Ask it: “What’s open in FreeCAD?”'])]
            self.detail_text.setText('\n'.join(f'{n}. {step}' for n, step in enumerate(steps, 1)) + '\n\n'
                                     'The connection status updates only after the assistant checks in. '
                                     'No AI account is assigned by CADWiz.' +
                                     (' ChatGPT and Codex are different apps; this route configures Codex.'
                                      if route == 'chatgpt' else '') +
                                     (' On Linux, use the official Claude Desktop Linux beta on its supported distribution. '
                                      'A website login alone is not a local connection. Sandboxed FreeCAD builds require separate verification.'
                                      if route == 'claude' and sys.platform.startswith('linux') else ''))
            if route == 'codex_cli':
                self.detail_text.setText('This is for Codex in a terminal window. If you use the Codex app, go back and choose Codex app.\n\n'
                    '1. Install the terminal version using the official instructions below.\n'
                    '2. In your terminal, run codex login and approve sign-in yourself.\n'
                    '3. Press Connect to add the existing CADWiz MCP adapter, with backup and Undo.\n'
                    '4. Start or restart Codex in the terminal, then ask: What is open in FreeCAD?\n\n'
                    'No desktop app is required. Authentication does not prove CAD readiness. '
                    'CADWiz does not run paid inference during discovery or setup.')
            self.download.setText('Get ' + name)
            self.connect.setText('Connect ' + name)
        else:
            self.detail_title.setText('Which AI do you use?')
            self.detail_text.setText('Choose your AI to see what this release supports.')
            self.explain_other(self.other.currentText())

    def explain_other(self, name):
        self.support.setText(name + ': no guided, CAD-qualified connection is available in this release. '
                             'A website account alone does not connect it to FreeCAD. '
                             'Gemini API and Mistral API enrollment are available in AI Wiz Management, '
                             'but enrollment does not enable model creation or automatic switching. '
                             'Use Claude Desktop or Codex for the existing assistant connection routes.')

    def open_download(self):
        _name, url, supported = desktop_route(self.route)
        if not supported:
            return
        self.panel.QtGui.QDesktopServices.openUrl(self.panel.QtCore.QUrl(url))

    def connect_chosen(self):
        from .setup_panel import select_app
        select_app(self.panel, self.route)
        # The panel's own Connect: it also turns the AI connection on, which is off at first.
        self.panel.connect_claude()
        self.refresh()

    def quick_connect(self, route):
        self.choose(route)
        self.connect_chosen()

    def busy(self, words=''):
        """Says what CADWiz is doing, on the page where the button was pressed."""
        for button in self.quick_buttons.values():
            button.setEnabled(not words)
        self.connect.setEnabled(not words)
        if words:
            self.quick_text.setText(words)
        else:
            self.quick_order = None

    def to_top(self):
        bar = self.scroll.verticalScrollBar()
        self.panel.QtCore.QTimer.singleShot(0, lambda: bar.setValue(0))

    def show_found(self, connected):
        from . import ai_here
        found = {} if connected else self.watch.now() or {}
        order = ai_here.in_order(found)
        if (order, found) == self.quick_order:
            return
        first = not self.quick.isVisibleTo(self.page) or self.quick_order == ([], {})
        self.quick_order = (order, dict(found))
        self.quick.setVisible(bool(found))
        if not found:
            return
        self.quick_text.setText(ai_here.sentence(found))
        layout = self.quick.layout()
        for key, button in self.quick_buttons.items():
            layout.removeWidget(button)
            button.setVisible(key in found)
        for key in order:
            button = self.quick_buttons[key]
            layout.addWidget(button)
            main = key == order[0] and (len(order) == 1 or list(found.values()).count('open') == 1)
            button.setStyleSheet('background: #1664c0; color: #ffffff; font-weight: 700;' if main else '')
        if first:
            self.stack.setCurrentIndex(0)      # the other choices, not one app's instructions
            self.to_top()

    def check_cli(self):
        if time.monotonic() - self.cli_checked < 30:
            return
        self.cli_checked = time.monotonic()
        def work():
            from .codex_cli import probe
            self.cli_result = probe()
        threading.Thread(target=work, name='CADWizCodexDiscovery', daemon=True).start()

    def refresh(self):
        apps = connected_apps(self.panel.bridge())
        self.show_found(bool(apps))
        self.status.setText(('CADWiz connector detected: ' + ', '.join(apps) +
                             '. This confirms a recent connector signal. To verify model access, '
                             'ask your assistant to inspect the open FreeCAD document.') if apps else
                            'Or choose another way' if self.watch.found and self.stack.currentIndex() == 0 else '' if self.watch.found else 'Choose your AI. Nothing is connected right now.')
        if getattr(self, 'route', '') == 'codex_cli':
            from .codex_cli import connection_status
            self.check_cli()
            result = connection_status(self.cli_result, self.panel.bridge()) if self.cli_result else None
            self.status.setText(('Codex in a terminal: ' + result['state'] + '. ' + result['guidance'])
                                if result else 'Checking for Codex in a terminal…')
        bridge = self.panel.bridge()
        now = [key for key in ('chatgpt', 'claude') if apps and bridge.connected_to(key)]
        if now and self.recorded not in now:
            try:
                atomic_write(self.record, json.dumps({'schema': 1, 'connection_seen': True, 'app': now[0]}))
                self.recorded = now[0]
            except (OSError, ValueError):
                pass  # A status-cache failure must never prevent CAD work.
        self.management.refresh()
