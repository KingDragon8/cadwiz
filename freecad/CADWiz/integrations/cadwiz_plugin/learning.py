# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""Optional, contextual learning through the existing assistant connection.

Learning requests are frozen beside the model like other founder requests. They
never change the model or silently revive the retired classic execution path.
"""
from __future__ import annotations

STYLES = {
    "Show me": "Demonstrate one step at a time on a separate practice copy or new practice document. Preserve my original model. Explain each action and its purpose, show the result, and wait for me before the next step.",
    "Guide me": "Let me do the work. Give one concrete FreeCAD action at a time, explain why, then inspect my result before proceeding. Do not modify the model for me unless I explicitly ask. Offer a hint or repeat when needed.",
    "Explain this": "Explain the selected feature, numbered mark, or current model in plain language. Describe its purpose, how it was made, and relevant printing considerations. Do not modify the model.",
}


def lesson_request(style: str, topic: str) -> dict:
    instruction = STYLES[style]
    return {"ask": f"Learning: {style}. Topic: {topic.strip() or 'the current model'}. {instruction}",
            "learning_style": style, "topic": topic.strip() or "the current model"}


class LearningPanel:
    def __init__(self, panel):
        self.panel = panel
        QtWidgets = panel.QtWidgets
        self.dialog = QtWidgets.QDialog(panel.content)
        self.dialog.setObjectName("CADWiz_Learning")
        self.dialog.setWindowTitle("Learn with CADWiz")
        self.dialog.setModal(False)
        self.dialog.resize(540, 560)
        self.dialog.finished.connect(lambda _result: panel.learn_button.setChecked(False))
        layout = QtWidgets.QVBoxLayout(self.dialog)
        intro = QtWidgets.QLabel(
            "Choose a topic and how to learn. Your AI assistant teaches in its chat. "
            "Paste the copied request there and press Send to start.", self.dialog)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.status = QtWidgets.QLabel("Choose a topic and a teaching style below.", self.dialog)
        self.status.setObjectName("CADWiz_Learning_Status")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("font-weight: bold; padding: 8px; color: #1565C0; background: #EDF3FF;")
        layout.addWidget(self.status)
        self.topic = QtWidgets.QComboBox(self.dialog)
        self.topic.setObjectName("CADWiz_Learning_Topic")
        self.topic.setEditable(True)
        self.topic.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.topic.setMinimumContentsLength(18)
        self.topic.addItems(["The current model or selected feature", "Create a printable bracket: sketch, dimensions, extrusion, rounded edges, print preparation", "Understand an assembly and its moving parts", "Improve first-layer bed adhesion"])
        layout.addWidget(self.topic)
        self.mode_buttons = {}
        descriptions = {
            "Show me": "Your assistant demonstrates on a practice copy and waits between steps.",
            "Guide me": "You do the work; your assistant gives one action at a time and checks your result.",
            "Explain this": "Your assistant explains the selected feature or model without changing it.",
        }
        choices = QtWidgets.QWidget(self.dialog)
        choice_row = QtWidgets.QHBoxLayout(choices)
        choice_row.setContentsMargins(0, 0, 0, 0)
        for style in STYLES:
            button = QtWidgets.QPushButton(style, self.dialog)
            button.setCheckable(True)
            button.setStyleSheet("QPushButton:checked { background: #1565C0; color: white; }")
            button.setToolTip(STYLES[style])
            button.clicked.connect(lambda _checked=False, chosen=style: self.request(chosen))
            self.mode_buttons[style] = button
            choice_row.addWidget(button)
        layout.addWidget(choices)
        self.descriptions = descriptions
        self.description = QtWidgets.QLabel("Show me demonstrates. Guide me lets you practise. Explain this describes the selected feature.", self.dialog)
        self.description.setWordWrap(True)
        layout.addWidget(self.description)
        self.preview = QtWidgets.QPlainTextEdit(self.dialog)
        self.preview.setObjectName("CADWiz_Learning_Request")
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Your lesson request will appear here when you choose a style.")
        self.preview.setMaximumHeight(115)
        layout.addWidget(self.preview)
        close = QtWidgets.QPushButton("Close", self.dialog)
        close.clicked.connect(self.dialog.close)
        layout.addWidget(close)

    def request(self, style):
        request = lesson_request(style, self.topic.currentText())
        for name, button in self.mode_buttons.items():
            button.setChecked(name == style)
        self.preview.setPlainText(request["ask"])
        self.description.setText(self.descriptions[style])
        try:
            self.panel.QtWidgets.QApplication.clipboard().setText(request["ask"])
        except Exception:
            self.status.setText("Clipboard unavailable. Copy the lesson request below into your AI assistant and press Send.")
            return
        try:
            shared = self.panel.freeze_for_claude(request=request)
        except Exception:
            shared = False
        context = ("The current view and marks are shared. " if shared is True else
                   "Current view sharing could not be confirmed. Ask your assistant to inspect the current model. ")
        self.status.setText("Lesson request copied. Paste it into your AI assistant and press Send. " + context)
