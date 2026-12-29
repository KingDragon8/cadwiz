"""Shared customer Help & Support page; no automatic message submission."""
from __future__ import annotations

HELP_PROMPT = 'CADWiz, help me.'
IDEA_PROMPT = "CADWiz, I've got an idea."
SUPPORT_URL = 'https://cadwiz.app/support'


def build_help_page(panel, details=None):
    W, C = panel.QtWidgets, panel.QtCore
    page = W.QWidget(panel.full)
    page.setObjectName('CADWiz_Help_Support_Page')
    outer = W.QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = W.QScrollArea(page)
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
    scroll.setFrameShape(W.QFrame.NoFrame)
    inner = W.QWidget(scroll)
    layout = W.QVBoxLayout(inner)
    layout.setSpacing(12)
    title = W.QLabel('Help & Support', inner)
    title.setStyleSheet('font-size: 22px; font-weight: 700;')
    layout.addWidget(title)
    intro = W.QLabel('Get help, share an idea, or contact the CADWiz team.', inner)
    intro.setWordWrap(True)
    layout.addWidget(intro)

    def copy(prompt):
        W.QApplication.clipboard().setText(prompt)
        panel.flash('Copied. Paste into your connected assistant and add your message.', panel.FOUNDER_BLUE, seconds=8.0)

    def section(name, title, words, button_text, callback):
        box = W.QGroupBox(title, inner)
        box.setStyleSheet('QGroupBox { font-size: 16px; font-weight: 700; } QGroupBox QLabel, QGroupBox QPushButton { font-weight: 400; }')
        box.setObjectName(name)
        column = W.QVBoxLayout(box)
        label = W.QLabel(words, box)
        label.setWordWrap(True)
        column.addWidget(label)
        button = W.QPushButton(button_text, box)
        button.setObjectName(name + '_Action')
        button.clicked.connect(lambda _checked=False: callback())
        column.addWidget(button)
        layout.addWidget(box)

    section('CADWiz_Help_Assistant', 'Ask your assistant — fully integrated with CADWiz',
            'Already connected? Simply say: CADWiz, help me.\n'
            'Then explain what you want to do or the problem you are having.',
            'Copy: CADWiz, help me', lambda: copy(HELP_PROMPT))
    section('CADWiz_Help_Idea', 'Got a suggestion for CADWiz — tell your assistant',
            "Say: CADWiz, I've got an idea.\nLeave your message, then ask your assistant to send it to the CADWiz team. "
            'It prepares the report for you to review before sending.',
            "Copy: CADWiz, I've got an idea", lambda: copy(IDEA_PROMPT))
    import webbrowser
    section('CADWiz_Help_Email', "Can't connect? Email the CADWiz team",
            'support@cadwiz.app\nYou can email us even if your assistant is not connected. '
            'Describe the problem or suggestion. Include the error message and your operating system, '
            'FreeCAD version and assistant name if known. Automatic support aims to reply promptly; reply to continue. '
            'No FreeCAD model file is required.',
            'Email support@cadwiz.app', lambda: webbrowser.open('mailto:support@cadwiz.app?subject=CADWiz%20help'))
    if details is not None:
        if hasattr(details, 'setTitle'):
            details.setTitle('Troubleshooting & report preview')
        details.setObjectName('CADWiz_Help_Details')
        details.hide()
        toggle = W.QPushButton('Show troubleshooting & installation tools', inner)
        toggle.setObjectName('CADWiz_Help_Troubleshooting')
        def expand():
            details.setVisible(not details.isVisible())
            toggle.setText('Hide troubleshooting & installation tools' if details.isVisible()
                           else 'Show troubleshooting & installation tools')
        toggle.clicked.connect(lambda _checked=False: expand())
        def report():
            details.show()
            toggle.setText('Hide troubleshooting & installation tools')
            panel.setup.report()
            scroll.ensureWidgetVisible(details)
        section('CADWiz_Help_Screenshot', 'Report a problem — optional screenshot',
                'Add a description and preview a screenshot before sending. Private panels are excluded automatically; '
                'if a safe picture cannot be prepared, the report uses text. Your CAD model is not attached.',
                'Prepare a problem report', report)
        layout.addWidget(toggle)
        layout.addWidget(details)
        details.hide()
    section('CADWiz_Help_Learn', 'Learn with CADWiz',
            'Get a demonstration, guided practice, or an explanation of a selected feature in your model.',
            'Open guided learning', panel.show_learning)
    website = W.QPushButton('Website help: cadwiz.app/support', inner)
    website.setObjectName('CADWiz_Help_Website')
    website.clicked.connect(lambda _checked=False: webbrowser.open(SUPPORT_URL))
    layout.addWidget(website)
    layout.addStretch(1)
    scroll.setWidget(inner)
    outer.addWidget(scroll)
    return page


def show_help(panel):
    if getattr(panel, 'help_page', None) is not None:
        panel.open_page(4)
        return
    dialog = panel.QtWidgets.QDialog(panel.content)
    dialog.setWindowTitle('CADWiz Help & Support')
    dialog.resize(640, 720)
    layout = panel.QtWidgets.QVBoxLayout(dialog)
    layout.addWidget(build_help_page(panel))
    close = panel.QtWidgets.QPushButton('Close', dialog)
    close.clicked.connect(dialog.accept)
    layout.addWidget(close)
    dialog.exec() if hasattr(dialog, 'exec') else dialog.exec_()
