# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""The Problems-and-fixes card and the Printing and Setup pages of the CADWiz panel
(ORDER-2026-10-18-03, docs/CADWIZ-PANEL-REDESIGN-PROPOSAL.md section 2.6).

Kept apart from `slim_panel.py` (the Creating page and the screen itself) because
these hold behaviour the founder can't check by eye: what counts as a problem,
the settings Claude reads and follows, exports and the print check. Slow lane.
"""
from __future__ import annotations

import contextlib
import json
import time
from importlib import import_module
from pathlib import Path
from typing import Any

from ...ai_freecad_core.cadwiz_screen.licences import read_licence
from ...ai_freecad_core.cadwiz_screen.preferences import (
    AI_BESIDE,
    BIG_CHANGES,
    EXPLANATIONS,
    LICENCE_CHOICES,
    MODEL_SITES,
    QUALITIES,
    QUESTIONS,
    TEXT_SIZES,
    FounderPreferences,
    Printer,
)
from ...ai_freecad_core.cadwiz_screen.problems import Problem, from_print_notes, summary_line
from ...ai_freecad_core.visual_communications.anchored import inches_first

CONCEPTS_MIN_HEIGHT = 160          # the design cards scroll; never sets the panel's height (ORDER-2026-10-19-01)
ASK_CLAUDE = "Now tell your assistant “fix it” in its app."
PRINT_TIME_HONEST = ("Print time and filament: your slicer shows these when you open the file in it. "
                     "CADWiz can't read them from {slicer} yet.")


CLAUDE_USAGE_LINE = ("Your assistant uses your chosen account's access and limits. "
                     "CADWiz does not add a per-question fee; free access and remaining capacity depend on the provider.")


def usage_lines(rows: list[dict[str, Any]]) -> list[str]:
    """The Setup page's Usage section. Founder, 2026-10-22: it says only that the
    assistant's subscription pays and there is no charge per question; the old
    built-in assistant's token tally is obsolete and no longer shown."""
    return [CLAUDE_USAGE_LINE]


CHATGPT_CONNECTED = "Codex connected"
CHATGPT_NOT_CONNECTED = "Codex not connected"
CHATGPT_TODO = ("Open Codex on this computer and ask what is open in FreeCAD. If it can't see FreeCAD, press Connect the Codex app. The chat must be set to This computer; one that runs in the cloud can't see FreeCAD.")
#: What to tell people about their AI app's questions: which answers are safe to make permanent.
APPROVAL_ADVICE = (
    "When your AI app asks permission\n"
    "Your app asks before it uses each CADWiz tool. You can choose Always allow for the ones that only look or resize, "
    "so it stops asking about those:\n"
    "  \u2022 Looking: Look at the open model, Take pictures, Measure, Check the model for printing, See what is selected, See what you are showing\n"
    "  \u2022 Resizing: Change sizes (it can only change numbers, and CADWiz saves a copy first)\n"
    "Leave the others on Ask, above all Build with code and Edit a shape with code. If you choose Always allow for those, "
    "your AI will then run code on your computer without showing you first. A whole part is normally one approval.")

CODEX_STEPS = ("To use Codex, open Connect your AI and choose Codex app. ChatGPT and Codex are different apps. "
               "Your existing account permissions and limits apply.")


def ai_lights(bridge: Any, choice: str) -> list[dict[str, str]]:
    """The connection lines at the top of the Creating page (ORDER-2026-10-19-02),
    for the AI app he picked ("auto", "claude" or "chatgpt"). A line is green only
    when that app's own copy of the CADWiz server said hello lately."""
    from .slim_panel import CONNECTED, GREEN, NOT_CONNECTED, NOT_CONNECTED_TODO, RED, connection

    from .runtime_control import access_error

    if bridge is None or access_error():
        return [connection(bridge)]
    claude_on = bridge.connected_to("claude") if hasattr(bridge, "connected_to") else bool(bridge.connected)
    chatgpt_on = bridge.connected_to("chatgpt") if hasattr(bridge, "connected_to") else False
    claude = ({"light": GREEN, "line": CONNECTED, "todo": ""} if claude_on
              else {"light": RED, "line": NOT_CONNECTED, "todo": NOT_CONNECTED_TODO})
    chatgpt = ({"light": GREEN, "line": CHATGPT_CONNECTED, "todo": ""} if chatgpt_on
               else {"light": RED, "line": CHATGPT_NOT_CONNECTED, "todo": CHATGPT_TODO})
    if choice == "claude":
        return [claude]
    if choice == "chatgpt":
        return [chatgpt]
    lights = [light for light, on in ((claude, claude_on), (chatgpt, chatgpt_on)) if on]
    return lights or [claude]


def wrapping_path(path: Any) -> str:
    """A folder's name that can continue on the next line. Windows' own is one unbroken word
    to Qt, and pushed the whole Settings page off the panel (FM-13)."""
    return str(path).replace("\\", "\\\u200b")


class AiChoice:
    """Top of the Creating page: which AI app he talks to -- Claude, ChatGPT, or
    whichever he has open -- and a light per app. Saved in his preferences."""

    def __init__(self, panel: Any, parent: Any) -> None:
        from ...ai_freecad_core.cadwiz_screen.preferences import AI_APPS

        self.panel = panel
        QtWidgets = panel.QtWidgets
        # One row (the panel puts its own light first): [light] [second light] ... Talk to [choice].
        self.row = QtWidgets.QHBoxLayout()
        self.row.setSpacing(10)
        self.second = QtWidgets.QLabel(parent)
        self.second.setObjectName("CADWiz_Connection_Light_2")
        self.second.setProperty("role", "light")
        self.second.setVisible(False)
        self.row.addWidget(self.second)
        self.row.addWidget(QtWidgets.QLabel("Talk to", parent))
        self.combo = QtWidgets.QComboBox(parent)
        self.combo.setObjectName("CADWiz_AI_App")
        self.combo.setMinimumWidth(0)
        self.combo.setMinimumContentsLength(8)
        self.combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.combo.setToolTip("Choose the assistant you use, or automatically use the open app.")
        self.combo.addItems(list(AI_APPS.values()))
        self.keys = list(AI_APPS)
        self.combo.setCurrentIndex(self.keys.index(panel.prefs.ai_app))
        self.combo.currentIndexChanged.connect(self.choose)
        self.row.addWidget(self.combo, 1)

    def choose(self, index: int) -> None:
        from .setup_panel import select_app
        select_app(self.panel, self.keys[index])
        self.refresh()

    def refresh(self) -> None:
        """Repaint the panel's light lines (and the strip light) for his choice."""
        panel = self.panel
        lights = ai_lights(panel.bridge(), panel.prefs.ai_app)
        first = lights[0]
        # Preserve the selected assistant's reconnect progress in the header.
        if getattr(panel, "connector", None) is not None:
            first = panel.light_now()
        panel.light.setText(f"● {first['line']}")
        panel.light.setStyleSheet(f"color: {first['light']}; font-weight: 700;")
        panel.todo.setText(first["todo"])
        panel.todo.setVisible(bool(first["todo"]))
        panel.strip_light.setStyleSheet(f"color: {first['light']}; font-size: 28px;")
        from .runtime_control import load as runtime_state
        from .slim_panel import AI_NOTICE
        panel.strip_light.setToolTip("\n".join([*(light["line"] for light in lights),
                                               *([AI_NOTICE] if runtime_state()["assistant_access"] else [])]))
        if len(lights) > 1:
            self.second.setText(f"● {lights[1]['line']}")
            self.second.setStyleSheet(f"color: {lights[1]['light']}; font-weight: 700;")
        self.second.setVisible(len(lights) > 1)


def licence_line(document: Any) -> str:
    """The Printing page's licence line: from the record CADWiz keeps beside an
    imported model (`<file>.source.json`), else 'your own design'."""
    file_name = str(getattr(document, "FileName", "") or "")
    if file_name:
        record = Path(file_name).with_suffix(".source.json")
        with contextlib.suppress(OSError, ValueError):
            data = json.loads(record.read_text(encoding="utf-8"))
            reading = read_licence(str(data.get("licence") or ""))
            source = str(data.get("source") or "")
            return f"Licence: {reading.plain}" + (f" (from {source})" if source else "")
    return "Licence: your own design -- yours to print and sell."


def visible_size_mm(document: Any) -> tuple[float, float, float] | None:
    """The size of what would print: visible solids and meshes only -- never
    FreeCAD's origin planes and axes, which are endless (found by eye 2026-10-18:
    they turned the bed-fit line into a 300-digit number)."""
    from .problems_watch import _parts, _visible

    box = None
    with contextlib.suppress(Exception):
        for _name, _label, solid in _parts(list(document.Objects)):
            bound = solid.BoundBox
            box = bound if box is None else box.united(bound)
        for obj in document.Objects:
            if str(getattr(obj, "TypeId", "")) == "Mesh::Feature" and _visible(obj):
                mesh = obj.Mesh.copy()
                with contextlib.suppress(Exception):
                    mesh.transform(obj.Placement.toMatrix())
                box = mesh.BoundBox if box is None else box.united(mesh.BoundBox)
    if box is None or max(box.XLength, box.YLength, box.ZLength) > 1e6:
        return None
    return (box.XLength, box.YLength, box.ZLength)


def bed_fit_line(size: tuple[float, float, float] | None, printer: Printer) -> str:
    if size is None:
        return "Fits the bed: nothing solid to measure yet."
    bed = sorted((printer.bed_x_mm, printer.bed_y_mm))
    footprint = sorted(size[:2])
    fits = footprint[0] <= bed[0] and footprint[1] <= bed[1] and size[2] <= printer.bed_z_mm
    words = " x ".join(inches_first(v) for v in size)
    return (f"Fits the {printer.name} bed: {'yes' if fits else 'NO'} -- the model is {words}; the bed is "
            f"{printer.bed_x_mm:g} x {printer.bed_y_mm:g} x {printer.bed_z_mm:g} mm.")


def _clear(layout: Any) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()


class ProblemsCard:
    """Problems and fixes, on the Creating page."""

    def __init__(self, panel: Any, parent: Any) -> None:
        self.panel = panel
        QtWidgets = panel.QtWidgets
        self.box, column = panel._section(parent, "Problems and fixes", "CADWiz_Problems")
        self.summary = QtWidgets.QLabel(self.box)
        self.summary.setObjectName("CADWiz_Problems_Summary")
        self.summary.setWordWrap(True)
        column.addWidget(self.summary)
        self.scroll = QtWidgets.QScrollArea(self.box)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.scroll.setMaximumHeight(230)
        holder = QtWidgets.QWidget(self.scroll)
        self.rows = QtWidgets.QVBoxLayout(holder)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.scroll.setWidget(holder)
        column.addWidget(self.scroll)
        self.scroll.hide()
        self.problems: list[Problem] = []
        self.keys: tuple[str, ...] | None = None
        self.signature: Any = None
        self.checked_at = 0.0

    def watch(self) -> None:
        """Called every second: look again only when the document or the connection changed."""
        from .problems_watch import find_problems, signature

        document = self.panel.document()
        bridge = self.panel.bridge()
        connected = bool(bridge is not None and bridge.connected)
        current = signature(document, connected)
        if current == self.signature and time.monotonic() - self.checked_at < 30:
            return
        self.signature, self.checked_at = current, time.monotonic()
        try:
            problems = find_problems(document, connected)
        except Exception:  # noqa: BLE001 - a failed look leaves the last list up
            return
        self.show(problems)

    def show(self, problems: list[Problem]) -> None:
        self.problems = problems
        self.summary.setText(summary_line(problems))
        keys = tuple(p.key + p.what for p in problems)
        if keys == self.keys:
            return
        self.keys = keys
        _clear(self.rows)
        for problem in problems:
            self.rows.addWidget(problem_row(self.panel, self.box, problem, with_show_me=True, with_go_back=True))
        self.scroll.setVisible(bool(problems))
        if problems:
            self.scroll.widget().adjustSize()
            self.scroll.setFixedHeight(min(260, self.scroll.widget().sizeHint().height() + 6))


def problem_row(panel: Any, parent: Any, problem: Problem, *, with_show_me: bool, with_go_back: bool) -> Any:
    """One problem: what, how to fix, and its buttons."""
    QtCore, QtWidgets = panel.QtCore, panel.QtWidgets
    row = QtWidgets.QFrame(parent)
    row.setObjectName("CADWiz_Problem")
    row.setProperty("role", "problem")
    column = QtWidgets.QVBoxLayout(row)
    column.setContentsMargins(8, 6, 8, 6)
    heading = QtWidgets.QLabel(problem.heading, row)
    heading.setStyleSheet("font-weight: 700; color: #B3261E;")
    heading.setWordWrap(True)
    what = QtWidgets.QLabel(problem.what, row)
    what.setWordWrap(True)
    fix = QtWidgets.QLabel("How to fix: " + problem.how_to_fix, row)
    fix.setWordWrap(True)
    more = QtWidgets.QLabel(problem.explanation, row)
    more.setWordWrap(True)
    more.setObjectName("CADWiz_Problem_Explanation")
    more.hide()
    for widget in (heading, what, fix, more):
        column.addWidget(widget)
    buttons = QtWidgets.QWidget(row)
    from .slim_panel import _make_flow_layout

    flow = _make_flow_layout(QtCore, QtWidgets)(buttons, 6)
    ask = QtWidgets.QPushButton("Ask to fix", buttons)
    ask.setObjectName("CADWiz_Problem_Ask_Claude")
    ask.clicked.connect(lambda: panel.ask_claude_to_fix(problem))
    explain = QtWidgets.QPushButton("Explain", buttons)
    explain.setObjectName("CADWiz_Problem_Explain")
    explain.setCheckable(True)
    explain.toggled.connect(more.setVisible)
    flow.addWidget(ask)
    flow.addWidget(explain)
    if with_show_me and problem.objects:
        show = QtWidgets.QPushButton("Show me", buttons)
        show.setObjectName("CADWiz_Problem_Show_Me")
        show.clicked.connect(lambda: panel.show_problem(problem))
        flow.addWidget(show)
    if with_go_back and problem.kind in ("rebuild", "sketch_open", "sketch_broken", "mesh_holes", "loose", "overlap"):
        back = QtWidgets.QPushButton("Go back to last good", buttons)
        back.setObjectName("CADWiz_Problem_Go_Back")
        back.clicked.connect(panel.go_back_to_last_good)
        flow.addWidget(back)
    column.addWidget(buttons)
    return row


class PrintingPage:
    """Printing: will it print, printer/material/quality, preview figures, export."""

    def __init__(self, panel: Any) -> None:
        self.panel = panel
        QtCore, QtWidgets = panel.QtCore, panel.QtWidgets
        self.last_export = ""
        self.page = QtWidgets.QWidget(panel.full)
        self.page.setObjectName("CADWiz_Printing_Page")
        scroll = QtWidgets.QScrollArea(self.page)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        inner = QtWidgets.QWidget(scroll)
        column = QtWidgets.QVBoxLayout(inner)
        column.setSpacing(10)
        column.setContentsMargins(0, 0, 8, 0)       # in line with the top of the panel

        check, c_col = panel._section(inner, "Will it print?", "CADWiz_Will_It_Print")
        button = QtWidgets.QPushButton("Check now", check)
        button.setObjectName("CADWiz_Check_Print")
        button.clicked.connect(self.check)
        self.verdict = QtWidgets.QLabel("Checks overhangs, thin parts, bed fit, whether it is a closed solid, and loose pieces.", check)
        self.verdict.setObjectName("CADWiz_Print_Verdict")
        self.verdict.setWordWrap(True)
        self.print_rows = QtWidgets.QVBoxLayout()
        c_col.addWidget(button)
        c_col.addWidget(self.verdict)
        c_col.addLayout(self.print_rows)
        column.addWidget(check)

        choice, p_col = panel._section(inner, "Printer, material and quality")
        form = QtWidgets.QFormLayout()
        p_col.addLayout(form)
        self.printer_choice = QtWidgets.QComboBox(choice)
        self.printer_choice.setObjectName("CADWiz_Print_Printer")
        self.material_choice = QtWidgets.QComboBox(choice)
        self.material_choice.setObjectName("CADWiz_Print_Material")
        self.quality_choice = QtWidgets.QComboBox(choice)
        self.quality_choice.setObjectName("CADWiz_Print_Quality")
        self.quality_choice.addItems(list(QUALITIES.values()))
        form.addRow("Printer", self.printer_choice)
        form.addRow("Material", self.material_choice)
        form.addRow("Quality", self.quality_choice)
        for combo in (self.printer_choice, self.material_choice, self.quality_choice):
            combo.activated.connect(self.save_choice)
        column.addWidget(choice)

        preview, v_col = panel._section(inner, "Print preview")
        self.bed_line = QtWidgets.QLabel(preview)
        self.bed_line.setObjectName("CADWiz_Print_Bed_Fit")
        self.bed_line.setWordWrap(True)
        self.time_line = QtWidgets.QLabel(preview)
        self.time_line.setObjectName("CADWiz_Print_Time")
        self.time_line.setWordWrap(True)
        v_col.addWidget(self.bed_line)
        v_col.addWidget(self.time_line)
        column.addWidget(preview)

        export, e_col = panel._section(inner, "Export")
        holder = QtWidgets.QWidget(export)
        from .slim_panel import _make_flow_layout

        flow = _make_flow_layout(QtCore, QtWidgets)(holder, 6)
        for fmt in ("3MF", "STL", "STEP"):
            fmt_button = QtWidgets.QPushButton(f"Export {fmt}", holder)
            fmt_button.setObjectName(f"CADWiz_Export_{fmt}")
            fmt_button.clicked.connect(lambda _c=False, f=fmt.lower(): self.export(f))
            flow.addWidget(fmt_button)
        folder = QtWidgets.QPushButton("Open the folder", holder)
        folder.setObjectName("CADWiz_Open_Export_Folder")
        folder.clicked.connect(self.open_folder)
        slicer = QtWidgets.QPushButton("Open in slicer", holder)
        slicer.setObjectName("CADWiz_Open_Slicer")
        slicer.clicked.connect(self.open_in_slicer)
        # Beta 1.0 report E-15 / I-7: a project file named .gcode once reached his printer.
        check_file = QtWidgets.QPushButton("Check a print file…", holder)
        check_file.setObjectName("CADWiz_Check_Print_File")
        check_file.setToolTip("Before printing: is it really G-code, and what bed and nozzle temperatures does it use?")
        check_file.clicked.connect(self.check_print_file)
        flow.addWidget(folder)
        flow.addWidget(slicer)
        flow.addWidget(check_file)
        self.export_result = QtWidgets.QLabel("Files go to CADWiz's project folder; nothing of yours is overwritten.", export)
        self.export_result.setObjectName("CADWiz_Export_Result")
        self.export_result.setWordWrap(True)
        self.licence = QtWidgets.QLabel(export)
        self.licence.setObjectName("CADWiz_Licence_Line")
        self.licence.setWordWrap(True)
        e_col.addWidget(holder)
        e_col.addWidget(self.export_result)
        e_col.addWidget(self.licence)
        column.addWidget(export)
        column.addStretch(1)
        scroll.setWidget(inner)
        layout = QtWidgets.QVBoxLayout(self.page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)

    def refresh(self) -> None:
        prefs = self.panel.prefs
        self._fill(self.printer_choice, [p.name for p in prefs.printers], prefs.default_printer)
        materials = [m.strip() for m in prefs.materials_on_hand.split(",") if m.strip()] or [prefs.print_material]
        self._fill(self.material_choice, materials, prefs.print_material)
        self.quality_choice.setCurrentIndex(list(QUALITIES).index(prefs.print_quality))
        document = self.panel.document()
        self.bed_line.setText(bed_fit_line(visible_size_mm(document) if document is not None else None, prefs.printer))
        self.time_line.setText(PRINT_TIME_HONEST.format(slicer=prefs.slicer or "your slicer"))
        self.licence.setText(licence_line(document) if document is not None else "")

    @staticmethod
    def _fill(combo: Any, items: list[str], current: str) -> None:
        blocked = combo.blockSignals(True)
        combo.clear()
        combo.addItems(items)
        if current in items:
            combo.setCurrentIndex(items.index(current))
        combo.blockSignals(blocked)

    def save_choice(self, *_args: Any) -> None:
        prefs = self.panel.prefs
        prefs.default_printer = self.printer_choice.currentText() or prefs.default_printer
        prefs.print_material = self.material_choice.currentText() or prefs.print_material
        prefs.print_quality = list(QUALITIES)[self.quality_choice.currentIndex()]
        self.panel.save_preferences()
        self.refresh()

    def check(self) -> None:
        panel = self.panel
        document = panel.document()
        if document is None:
            self.verdict.setText(panel.NO_MODEL)
            return
        self.verdict.setText("Checking…")
        panel.QtWidgets.QApplication.processEvents()
        reply = panel._call("check_print", {"document": document.Name})
        from .problems_watch import find_problems

        extra = [p for p in find_problems(document, True) if p.kind in ("loose", "mesh_holes")]
        _clear(self.print_rows)
        if not reply.get("ok"):
            self.verdict.setText(reply.get("say_to_founder") or "The check did not finish.")
            return
        problems = from_print_notes([str(n) for n in reply.get("notes") or []]) + extra
        printer = reply.get("printer") or "your printer"
        if reply.get("ready") and not problems:
            self.verdict.setText(f"Ready to print on {printer}.")
        else:
            self.verdict.setText(f"Not ready to print on {printer} yet: {len(problems)} thing{'s' if len(problems) != 1 else ''} to look at.")
        for problem in problems:
            self.print_rows.addWidget(problem_row(panel, self.page, problem, with_show_me=False, with_go_back=False))
        self.refresh()

    def export(self, fmt: str) -> None:
        panel = self.panel
        document = panel.document()
        if document is None:
            self.export_result.setText(panel.NO_MODEL)
            return
        self.export_result.setText("Exporting…")
        reply = panel._call("export", {"format": fmt, "document": document.Name})
        if reply.get("ok") and reply.get("path"):
            self.last_export = str(reply["path"])
            paths = [str(p) for p in reply.get("paths") or [self.last_export]]
            if len(paths) > 1:
                self.export_result.setText(f"Saved {len(paths)} print files, one per part, in {wrapping_path(Path(paths[0]).parent)}:\n"
                                           + "\n".join(Path(p).name for p in paths))
            else:
                self.export_result.setText(wrapping_path(f"Saved {self.last_export}"))
        else:
            self.export_result.setText(reply.get("say_to_founder") or "The export did not finish.")

    def open_folder(self) -> None:
        folder = Path(self.last_export).parent if self.last_export else None
        session = self.panel.session()
        if folder is None and session is not None:
            folder = Path(session.project.folder) / "exports"
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=True)
            self.panel.QtGui.QDesktopServices.openUrl(self.panel.QtCore.QUrl.fromLocalFile(str(folder)))

    def check_print_file(self) -> None:
        from ...ai_freecad_core.export_check import check_print_file

        chosen, _filter = self.panel.QtWidgets.QFileDialog.getOpenFileName(
            self.page, "Check a print file", str(Path.home()), "Print files (*.gcode *.gco *.g *.bgcode);;All files (*)")
        if chosen:
            report = check_print_file(chosen, material=str(self.panel.prefs.print_material or ""))
            self.export_result.setText(("✔ " if report.printable else "✖ ") + report.say())

    def open_in_slicer(self) -> None:
        if not self.last_export or not Path(self.last_export).is_file():
            self.export_result.setText("Export a 3MF or STL first, then open it in the slicer.")
            return
        slicer = str(self.panel.prefs.slicer or "")
        if slicer.lower().endswith(".exe") and Path(slicer).is_file():
            import subprocess

            subprocess.Popen([slicer, self.last_export])  # noqa: S603 - his own slicer, on his own file
        else:
            from . import claude_app

            kind = Path(self.last_export).suffix
            url = self.panel.QtCore.QUrl.fromLocalFile(self.last_export)
            # Windows would ask the user to pick an app and report success (FM-10)
            if not claude_app.takes_file(kind) or not self.panel.QtGui.QDesktopServices.openUrl(url):
                self.export_result.setText(f"This computer doesn't know which app opens {kind[1:].upper()} files. Open your slicer and drag "
                                           f"{Path(self.last_export).name} onto it. Open the folder, above, shows you where it is.")
                return
        self.export_result.setText(f"Opened {Path(self.last_export).name} in your slicer.")


class SetupPage:
    """Setup: connection, my workshop, how Claude works with you, models and
    licences, saving and versions, help, the build number."""

    def __init__(self, panel: Any) -> None:
        self.panel = panel
        QtCore, QtWidgets = panel.QtCore, panel.QtWidgets
        self.page = QtWidgets.QWidget(panel.full)
        self.page.setObjectName("CADWiz_Setup_Page")
        scroll = QtWidgets.QScrollArea(self.page)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        inner = QtWidgets.QWidget(scroll)
        column = QtWidgets.QVBoxLayout(inner)
        column.setSpacing(10)
        column.setContentsMargins(0, 0, 8, 0)       # in line with the top of the panel

        link, l_col = panel._section(inner, "Connection")
        self.light = QtWidgets.QLabel(link)
        self.light.setObjectName("CADWiz_Setup_Light")
        self.tools = QtWidgets.QLabel(link)
        self.tools.setObjectName("CADWiz_Setup_Tool_Count")
        self.light.setWordWrap(True)
        self.tools.setWordWrap(True)
        steps = QtWidgets.QLabel(
            "The AI connection is off until you turn it on. CADWiz remembers your choice.\n"
            "When the light is red:\n"
            "1. Press the button at the top; it opens the app you chose under Talk to.\n"
            "2. Keep FreeCAD open: CADWiz starts with it.\n"
            "3. Claude Desktop: in a chat, check that CADWiz is switched on under the + (Search and tools) button.\n"
            "4. Still red: quit the app fully (right-click its icon by the clock, Quit) and open it again.", link)
        steps.setWordWrap(True)
        approvals = QtWidgets.QLabel(APPROVAL_ADVICE, link)
        approvals.setObjectName("CADWiz_Approval_Advice")
        approvals.setWordWrap(True)
        codex = QtWidgets.QLabel(CODEX_STEPS, link)
        codex.setObjectName("CADWiz_Setup_ChatGPT_Steps")
        codex.setWordWrap(True)
        for widget in (self.light, self.tools, steps, approvals, codex):
            l_col.addWidget(widget)
        advanced = QtWidgets.QLabel("Advanced: manual settings are only needed if the main Connect button cannot configure your assistant.", link)
        advanced.setWordWrap(True)
        l_col.addWidget(advanced)
        self.manual_connection_button = QtWidgets.QPushButton("Manual connection settings", link)
        self.manual_connection_button.setObjectName("CADWiz_Manual_Connection")
        self.manual_connection_button.clicked.connect(panel.manual_connection)
        l_col.addWidget(self.manual_connection_button)
        controls = QtWidgets.QVBoxLayout()
        for text, name, handler in [
            ('Turn off AI connection', 'CADWiz_Disconnect_AI', self.disconnect_ai),
            ('Disable CADWiz', 'CADWiz_Disable', self.disable_cadwiz),
            ('Cancel operation', 'CADWiz_Cancel_Operation', self.cancel_operation),
        ]:
            button = QtWidgets.QPushButton(text, link)
            button.setObjectName(name)
            button.clicked.connect(handler)
            controls.addWidget(button)
        l_col.addLayout(controls)
        self.scroll, self.link = scroll, link
        column.addWidget(link)

        shop, s_col = panel._section(inner, "My workshop", "CADWiz_My_Workshop")
        form = QtWidgets.QFormLayout()
        s_col.addLayout(form)
        printers_row = QtWidgets.QHBoxLayout()
        self.printer_list = QtWidgets.QComboBox(shop)
        self.printer_list.setObjectName("CADWiz_Setup_Printers")
        self.printer_list.currentIndexChanged.connect(self._show_printer)
        add = QtWidgets.QPushButton("Add a printer", shop)
        add.clicked.connect(self.add_printer)
        printers_row.addWidget(self.printer_list, 1)
        printers_row.addWidget(add)
        form.addRow("Printers", printers_row)
        self.printer_name = QtWidgets.QLineEdit(shop)
        self.bed = [QtWidgets.QDoubleSpinBox(shop) for _ in range(3)]
        from .slim_panel import _make_flow_layout
        bed_row = _make_flow_layout(QtCore, QtWidgets)(None, 6)
        for spin in self.bed:
            spin.setRange(10, 2000)
            spin.setSuffix(" mm")
            bed_row.addWidget(spin)
        self.nozzle = QtWidgets.QDoubleSpinBox(shop)
        self.nozzle.setRange(0.1, 2.0)
        self.nozzle.setSingleStep(0.1)
        self.nozzle.setSuffix(" mm")
        self.default_box = QtWidgets.QCheckBox("This is my default printer", shop)
        form.addRow("Name", self.printer_name)
        form.addRow("Bed (width, depth, height)", bed_row)
        form.addRow("Nozzle", self.nozzle)
        form.addRow("", self.default_box)
        self.materials = QtWidgets.QLineEdit(shop)
        self.materials.setPlaceholderText("PLA, PETG, TPU")
        self.slicer = QtWidgets.QLineEdit(shop)
        self.slicer.setPlaceholderText("A slicer's name, or the full path of its .exe")
        self.units = QtWidgets.QComboBox(shop)
        self.units.addItems(["Inches first (mm beside)", "Millimetres first (inches beside)"])
        self.text_size = QtWidgets.QComboBox(shop)
        self.text_size.addItems([f"{px} px" for px in TEXT_SIZES])
        form.addRow("Materials on hand", self.materials)
        form.addRow("Slicer", self.slicer)
        form.addRow("Units", self.units)
        form.addRow("Text size", self.text_size)
        column.addWidget(shop)

        how, h_col = panel._section(inner, "How your assistant works with you", "CADWiz_How_Claude_Works")
        note = QtWidgets.QLabel("Your assistant reads these through CADWiz and follows them. For lessons, ask it in its app "
                                "(“teach me how fillets work”).", how)
        note.setWordWrap(True)
        h_col.addWidget(note)
        how_form = QtWidgets.QFormLayout()
        h_col.addLayout(how_form)
        self.explanations = self._combo(how, EXPLANATIONS, "CADWiz_Setup_Explanations")
        self.questions = self._combo(how, QUESTIONS, "CADWiz_Setup_Questions")
        self.big_changes = self._combo(how, BIG_CHANGES, "CADWiz_Setup_Big_Changes")
        how_form.addRow("Explanations", self.explanations)
        how_form.addRow("Questions before building", self.questions)
        how_form.addRow("Before big changes", self.big_changes)
        self.ai_beside = self._combo(how, AI_BESIDE, "CADWiz_Setup_AI_Beside")
        how_form.addRow("My AI, with the CADWiz icon", self.ai_beside)
        column.addWidget(how)

        models, m_col = panel._section(inner, "Models and licences")
        models_form = QtWidgets.QFormLayout()
        m_col.addLayout(models_form)
        self.licences = self._combo(models, LICENCE_CHOICES, "CADWiz_Setup_Licences")
        models_form.addRow("Downloaded models", self.licences)
        sites = _make_flow_layout(QtCore, QtWidgets)(None, 10)
        self.sites = {}
        for site in MODEL_SITES:
            box = QtWidgets.QCheckBox(site, models)
            sites.addWidget(box)
            self.sites[site] = box
        models_form.addRow("Sites to search for models", sites)
        column.addWidget(models)

        saving, v_col = panel._section(inner, "Saving and versions")
        folder_row = QtWidgets.QHBoxLayout()
        self.folder = QtWidgets.QLabel(saving)
        self.folder.setWordWrap(True)
        choose = QtWidgets.QPushButton("Choose…", saving)
        choose.clicked.connect(self.choose_folder)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(choose)
        v_col.addLayout(folder_row)
        # Beta 1.0 report E-4: CADWiz refused his helmet folder and nothing let him allow it.
        v_col.addWidget(QtWidgets.QLabel("Folders CADWiz may open (your Documents folder always can):", saving))
        self.cad_folder_list = QtWidgets.QListWidget(saving)
        self.cad_folder_list.setObjectName("CADWiz_Setup_CAD_Folders")
        self.cad_folder_list.setMaximumHeight(90)
        v_col.addWidget(self.cad_folder_list)
        cad_row = _make_flow_layout(QtCore, QtWidgets)(None, 6)
        add_folder = QtWidgets.QPushButton("Add folder…", saving)
        add_folder.setObjectName("CADWiz_Setup_Add_CAD_Folder")
        add_folder.clicked.connect(self.add_cad_folder)
        remove_folder = QtWidgets.QPushButton("Remove", saving)
        remove_folder.setObjectName("CADWiz_Setup_Remove_CAD_Folder")
        remove_folder.clicked.connect(self.remove_cad_folder)
        cad_row.addWidget(add_folder)
        cad_row.addWidget(remove_folder)
        v_col.addLayout(cad_row)
        shown_row = QtWidgets.QHBoxLayout()
        self.versions_shown = QtWidgets.QSpinBox(saving)
        self.versions_shown.setRange(1, 500)
        shown_row.addWidget(QtWidgets.QLabel("Versions on the time slider", saving))
        shown_row.addWidget(self.versions_shown)
        shown_row.addStretch(1)
        v_col.addLayout(shown_row)
        always = QtWidgets.QLabel("Always on: a version is saved before every change your assistant makes. CADWiz never deletes a version.", saving)
        always.setWordWrap(True)
        v_col.addWidget(always)
        column.addWidget(saving)

        usage, u_col = panel._section(inner, "Usage", "CADWiz_Setup_Usage")
        self.usage = QtWidgets.QLabel(usage)
        self.usage.setObjectName("CADWiz_Setup_Usage_Lines")
        self.usage.setWordWrap(True)
        u_col.addWidget(self.usage)
        column.addWidget(usage)

        save_row = QtWidgets.QHBoxLayout()
        save = QtWidgets.QPushButton("Save settings", inner)
        save.setObjectName("CADWiz_Save_Settings")
        save.setProperty("role", "primary")
        save.clicked.connect(self.save)
        self.saved = QtWidgets.QLabel(inner)
        self.saved.setWordWrap(True)
        save_row.addWidget(save)
        save_row.addWidget(self.saved, 1)
        column.addLayout(save_row)

        help_box, x_col = panel._section(inner, "Help & Support")
        self.help_box = help_box
        contact = QtWidgets.QLabel("<b>Software support:</b> <a href='mailto:support@cadwiz.app'>support@cadwiz.app</a><br>"
                                  "<a href='https://cadwiz.app/support'>cadwiz.app/support</a> — help and feedback options.<br>"
                                  "Automatic support tries to reply promptly. Reply to continue; the owner receives a private copy.<br>"
                                  "Do not send API keys or passwords. Reports and model files are not attached automatically.", help_box)
        contact.setWordWrap(True)
        contact.setOpenExternalLinks(True)
        x_col.addWidget(contact)
        from .support_help import show_help
        support_choices = QtWidgets.QPushButton("Help, suggestions & email", help_box)
        support_choices.clicked.connect(lambda _checked=False: show_help(panel))
        x_col.addWidget(support_choices)
        from .slim_panel import EXAMPLE_SENTENCES

        x_col.addWidget(QtWidgets.QLabel("Try saying to your assistant:", help_box))
        for sentence in EXAMPLE_SENTENCES:
            row = QtWidgets.QHBoxLayout()
            words = QtWidgets.QLabel(f"“{sentence}”", help_box)
            words.setWordWrap(True)
            copy = QtWidgets.QPushButton("Copy", help_box)
            copy.clicked.connect(lambda _c=False, s=sentence: QtWidgets.QApplication.clipboard().setText(s))
            row.addWidget(words, 1)
            row.addWidget(copy)
            x_col.addLayout(row)
        # Users do not guess that the chat itself can file a report; say so beside the button.
        easiest = QtWidgets.QLabel("<b>Easiest:</b> just tell your assistant <i>“Send this problem to the CADWiz team.”</i> "
                                   "It writes the report and shows it to you before anything is sent.", help_box)
        easiest.setObjectName("CADWiz_Report_By_Chat")
        easiest.setWordWrap(True)
        easiest.setStyleSheet(f"background: #EEF2F8; border-left: 4px solid {panel.FOUNDER_BLUE}; padding: 4px 6px;")
        x_col.addWidget(easiest)
        self.report_note = QtWidgets.QLineEdit(help_box)
        self.report_note.setPlaceholderText("What went wrong, in a few words")
        report = QtWidgets.QPushButton("Report a problem", help_box)
        report.setObjectName("CADWiz_Report_Problem")
        report.clicked.connect(self.report)
        self.report_result = QtWidgets.QLabel("Takes a picture of FreeCAD, adds the errors and your note, and shows you "
                                              "exactly what would go before you press Send.", help_box)
        self.report_result.setWordWrap(True)
        # ORDER-2026-10-22-04: the one-click send. Report a problem shows this preview;
        # pressing Send is the user's yes. The sending itself is feedback.py's, on a
        # background thread -- the window keeps answering while cadwiz.app is asked.
        self.report_preview = QtWidgets.QFrame(help_box)
        self.report_preview.setObjectName("CADWiz_Report_Preview")
        self.report_preview.setStyleSheet("QFrame#CADWiz_Report_Preview { border: 1px solid #C9D2E0; background: #FAFBFD; }")
        p_col = QtWidgets.QVBoxLayout(self.report_preview)
        self.report_picture = QtWidgets.QLabel(self.report_preview)
        self.report_preview_text = QtWidgets.QLabel(self.report_preview)
        self.report_preview_text.setObjectName("CADWiz_Report_Preview_Text")
        self.report_preview_text.setWordWrap(True)
        self.report_preview_text.setTextFormat(panel.QtCore.Qt.PlainText)
        send_row = _make_flow_layout(QtCore, QtWidgets)(None, 6)
        self.report_send = QtWidgets.QPushButton("Send to the CADWiz team", self.report_preview)
        self.report_send.setObjectName("CADWiz_Report_Send")
        self.report_send.setProperty("role", "primary")
        self.report_send.clicked.connect(self.send_report)
        not_now = QtWidgets.QPushButton("Don't send", self.report_preview)
        not_now.setObjectName("CADWiz_Report_Not_Now")
        not_now.clicked.connect(self.cancel_report)
        send_row.addWidget(self.report_send)
        send_row.addWidget(not_now)
        p_col.addWidget(self.report_picture)
        p_col.addWidget(self.report_preview_text)
        p_col.addLayout(send_row)
        self.report_preview.hide()
        self._pending_send: dict[str, Any] | None = None
        # ORDER-2026-10-21-01 (Addendum One B3): Get help opens cadwiz.app/feedback with the
        # form filled in -- versions, and the report id when there is a recent report.
        get_help = QtWidgets.QPushButton("Get help", help_box)
        get_help.setObjectName("CADWiz_Get_Help")
        get_help.setToolTip("Opens cadwiz.app/feedback in your browser with CADWiz's versions (and your latest report's id) filled in")
        get_help.clicked.connect(self.get_help)
        self.last_report_id = ""
        x_col.addWidget(self.report_note)
        buttons = _make_flow_layout(self.panel.QtCore, QtWidgets)(None, 6)
        buttons.addWidget(report)
        buttons.addWidget(get_help)
        doctor = QtWidgets.QPushButton("Check Installation", help_box)
        doctor.setObjectName("CADWiz_Doctor")
        doctor.setToolTip("Offline installation checks. No repairs, uploads or new FreeCAD windows.")
        doctor.clicked.connect(self.run_doctor)
        buttons.addWidget(doctor)
        repair = QtWidgets.QPushButton('Repair CADWiz', help_box)
        repair.setObjectName('CADWiz_Repair_Installation')
        repair.clicked.connect(self.repair_installation)
        buttons.addWidget(repair)
        x_col.addLayout(buttons)
        ai_help = QtWidgets.QPushButton("Copy assistant instructions", help_box)
        ai_help.setObjectName("CADWiz_Copy_AI_Help")
        ai_help.clicked.connect(self.copy_ai_help)
        x_col.addWidget(ai_help)
        recovery = _make_flow_layout(self.panel.QtCore, QtWidgets)(None, 6)
        health = QtWidgets.QPushButton("Check part editability", help_box)
        health.setObjectName("CADWiz_Check_Model_Health")
        health.clicked.connect(self.check_model_health)
        reset = QtWidgets.QPushButton("Reset CADWiz Layout", help_box)
        reset.setObjectName("CADWiz_Reset_Layout_Button")
        reset.clicked.connect(lambda: self.panel.host.reset_layout())
        recovery.addWidget(health)
        recovery.addWidget(reset)
        x_col.addLayout(recovery)
        construction = QtWidgets.QCheckBox("Show construction geometry", help_box)
        construction.setObjectName("CADWiz_Show_Construction")
        construction.toggled.connect(self.show_construction)
        self.construction = construction
        x_col.addWidget(construction)
        clean = QtWidgets.QPushButton("Clean model view", help_box)
        clean.setObjectName("CADWiz_Clean_Model_View")
        clean.clicked.connect(lambda: self.show_construction(False))
        x_col.addWidget(clean)
        x_col.addWidget(self.report_result)
        x_col.addWidget(self.report_preview)
        # The same controls live in the dedicated Help & Support page; no duplicates.

        from .slim_panel import _build_line

        self.build = QtWidgets.QLabel(_build_line(), inner)
        self.build.setObjectName("CADWiz_Build")
        self.build.setWordWrap(True)
        self.build.setStyleSheet("color: #5F6368;")
        column.addWidget(self.build)
        column.addStretch(1)
        scroll.setWidget(inner)
        layout = QtWidgets.QVBoxLayout(self.page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)
        self._printers: list[Printer] = []

    def _combo(self, parent: Any, choices: dict[str, str], name: str) -> Any:
        combo = self.panel.QtWidgets.QComboBox(parent)
        combo.setObjectName(name)
        combo.addItems(list(choices.values()))
        return combo

    def refresh(self) -> None:
        prefs: FounderPreferences = self.panel.prefs
        from .session import TOOL_NAMES

        lights = ai_lights(self.panel.bridge(), prefs.ai_app)
        light = lights[0]
        self.light.setText("\n".join(f"● {each['line']}" for each in lights))
        self.light.setStyleSheet(f"color: {light['light']}; font-weight: 700;")
        self.tools.setText(f"{len(TOOL_NAMES)} CADWiz tools are available to your assistant.")
        self._printers = [Printer(p.name, p.bed_x_mm, p.bed_y_mm, p.bed_z_mm, p.nozzle_mm) for p in prefs.printers]
        self._default = prefs.default_printer
        blocked = self.printer_list.blockSignals(True)
        self.printer_list.clear()
        self.printer_list.addItems([p.name for p in self._printers])
        self.printer_list.setCurrentIndex([p.name for p in self._printers].index(prefs.default_printer))
        self.printer_list.blockSignals(blocked)
        self._current = self.printer_list.currentIndex()
        self._load_printer(self._current)
        self.materials.setText(prefs.materials_on_hand)
        self.slicer.setText(prefs.slicer)
        self.units.setCurrentIndex(0 if prefs.inches_first else 1)
        self.text_size.setCurrentIndex(TEXT_SIZES.index(prefs.text_px))
        self.explanations.setCurrentIndex(list(EXPLANATIONS).index(prefs.explanations))
        self.questions.setCurrentIndex(list(QUESTIONS).index(prefs.questions))
        self.big_changes.setCurrentIndex(list(BIG_CHANGES).index(prefs.big_changes))
        self.ai_beside.setCurrentIndex(list(AI_BESIDE).index(prefs.ai_beside))
        self.licences.setCurrentIndex(list(LICENCE_CHOICES).index(prefs.licences))
        for site, box in self.sites.items():
            box.setChecked(site in prefs.model_sites)
        session = self.panel.session()
        from ...ai_freecad_core.ai_master.project_store import default_projects_root
        current = self.panel.document()
        folder = str(getattr(current, "FileName", "") or "not saved yet")
        configured = prefs.project_folder or str(default_projects_root())
        self.folder.setText(wrapping_path(f"Current file: {folder}\nNew project root: {configured}"))
        self._folder = prefs.project_folder
        document = self.panel.document()
        from ..ai_master.parametric_checks import REFERENCE_TYPES
        showing = document is not None and any(bool(getattr(o, "Visibility", False)) for o in document.Objects if str(o.TypeId).startswith(REFERENCE_TYPES))
        self.construction.blockSignals(True)
        self.construction.setChecked(bool(showing))
        self.construction.blockSignals(False)
        self.versions_shown.setValue(prefs.versions_shown)
        self._show_cad_folders()
        self.saved.setText("")
        from ...ai_freecad_core.ai.spend_guard import _log_rows

        self.usage.setText("\n\n".join(usage_lines(_log_rows())))

    def _load_printer(self, index: int) -> None:
        if not 0 <= index < len(self._printers):
            return
        printer = self._printers[index]
        self.printer_name.setText(printer.name)
        for spin, value in zip(self.bed, (printer.bed_x_mm, printer.bed_y_mm, printer.bed_z_mm)):
            spin.setValue(value)
        self.nozzle.setValue(printer.nozzle_mm)
        self.default_box.setChecked(printer.name == self.panel.prefs.default_printer)

    def disconnect_ai(self) -> None:
        from .runtime_control import set_state
        set_state(assistant_access=False)
        bridge = self.panel.bridge()
        if bridge is not None:
            (getattr(bridge, 'close', None) or bridge.cancel_operations)()
        self.panel.refresh()

    def disable_cadwiz(self) -> None:
        from .addon import disable_runtime
        disable_runtime()

    def cancel_operation(self) -> None:
        bridge = self.panel.bridge()
        if bridge is not None and getattr(bridge, 'active_tool', ''):
            bridge.cancel_operations()
            self.tools.setText('Cancellation requested. Waiting for the worker to stop safely; the accepted model is preserved.')
        else:
            self.tools.setText('No CADWiz operation is running.')

    def _keep_printer(self, index: int) -> None:
        if not 0 <= index < len(self._printers):
            return
        name = self.printer_name.text().strip() or self._printers[index].name
        self._printers[index] = Printer(name, self.bed[0].value(), self.bed[1].value(), self.bed[2].value(), self.nozzle.value())
        if self.default_box.isChecked():
            self._default = name

    def _show_printer(self, index: int) -> None:
        self._keep_printer(getattr(self, "_current", index))
        self._current = index
        self._load_printer(index)

    def add_printer(self) -> None:
        self._keep_printer(self._current)
        name = f"Printer {len(self._printers) + 1}"
        self._printers.append(Printer(name))
        self.printer_list.addItem(name)
        self.printer_list.setCurrentIndex(len(self._printers) - 1)

    def choose_folder(self) -> None:
        chosen = self.panel.QtWidgets.QFileDialog.getExistingDirectory(self.page, "Project folder", self._folder or str(Path.home()))
        if chosen:
            self._folder = chosen
            self.folder.setText(wrapping_path(f"Project folder: {chosen}"))

    def _show_cad_folders(self) -> None:
        from .session import listed_cad_folders

        self.cad_folder_list.clear()
        self.cad_folder_list.addItems(listed_cad_folders())

    def add_cad_folder(self) -> None:
        """Saved at once, like the folder list in File Explorer -- no Save settings needed."""
        from .session import add_cad_folder

        chosen = self.panel.QtWidgets.QFileDialog.getExistingDirectory(self.page, "A folder CADWiz may open", str(Path.home()))
        if chosen:
            add_cad_folder(chosen)
            self._show_cad_folders()
            self.saved.setText(f"Added. CADWiz may now open files in {chosen}.")

    def remove_cad_folder(self) -> None:
        from .session import remove_cad_folder

        item = self.cad_folder_list.currentItem()
        if item is not None:
            remove_cad_folder(item.text())
            self._show_cad_folders()
            self.saved.setText("Removed. Files you already have open are not affected.")

    def save(self) -> None:
        self._keep_printer(self._current)
        try:
            prefs = FounderPreferences(
                printers=self._printers, default_printer=self._default, materials_on_hand=self.materials.text().strip() or "PLA",
                print_material=self.panel.prefs.print_material, print_quality=self.panel.prefs.print_quality,
                slicer=self.slicer.text().strip(), inches_first=self.units.currentIndex() == 0,
                text_px=TEXT_SIZES[self.text_size.currentIndex()], explanations=list(EXPLANATIONS)[self.explanations.currentIndex()],
                questions=list(QUESTIONS)[self.questions.currentIndex()], big_changes=list(BIG_CHANGES)[self.big_changes.currentIndex()],
                ai_beside=list(AI_BESIDE)[self.ai_beside.currentIndex()],
                licences=list(LICENCE_CHOICES)[self.licences.currentIndex()],
                model_sites=[site for site, box in self.sites.items() if box.isChecked()] or list(MODEL_SITES),
                project_folder=self._folder or "", versions_shown=self.versions_shown.value())
        except ValueError as error:
            self.saved.setText(f"Not saved: {error}.")
            return
        session = self.panel.session()
        selected = None
        if session is not None and self._folder:
            from ...ai_freecad_core.ai_master.project_store import Project
            try:
                selected = Project.open(session.project.name, root=self._folder)
            except OSError:
                self.saved.setText("That folder is unavailable. Existing projects and saved preferences were kept.")
                return
        previous = self.panel.prefs
        self.panel.prefs = prefs
        try:
            self.panel.save_preferences()
        except (OSError, ValueError) as error:
            self.panel.prefs = previous
            self.saved.setText(f"Preferences were not saved: {error}")
            return
        if selected is not None:
            session.project = selected
            session.register_project_root(selected.folder)
        self.saved.setText("Saved. Your assistant follows these from its next message.")
        self.refresh()

    def report(self) -> None:
        panel = self.panel
        from .session import plugin_data_dir
        from .slim_panel import _build_line, connection

        folder = plugin_data_dir() / "reports"
        folder.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        picture = folder / f"report-{stamp}.png"
        from .support_screenshot import capture, POLICY
        capture(import_module("FreeCADGui"), import_module("FreeCAD"), picture)
        lines = ["CADWiz problem report", f"What went wrong: {self.report_note.text().strip() or '(no note)'}",
                 _build_line() or "Build: not recorded", f"Connection: {connection(panel.bridge())['line']}"]
        with contextlib.suppress(Exception):
            lines.append("FreeCAD " + ".".join(import_module("FreeCAD").Version()[:3]))
        document = panel.document()
        lines.append(f"Open model: {document.Label if document is not None else 'none'}")
        session = panel.session()
        log = Path(getattr(session, "log_path", "") or "") if session is not None else plugin_data_dir() / "tool-calls.jsonl"
        if log.is_file():
            with contextlib.suppress(Exception):
                for row in log.read_text(encoding="utf-8").splitlines()[-10:]:
                    entry = json.loads(row)
                    lines.append(f"{entry.get('utc')} {entry.get('tool')} {'ok' if entry.get('ok') else 'FAILED: ' + str(entry.get('detail', ''))[:160]}")
        if picture.is_file():
            lines.append(f"Picture: {picture}")
        from .error_report import write_report
        from .feedback import panel_report_message

        note = self.report_note.text().strip()
        problems = list(getattr(getattr(panel, "problems_card", None), "problems", []) or [])
        for problem in problems:
            lines.append(f"Problem on screen: {problem.what}")

        def copy_picture(path: Path) -> bool:
            if not picture.is_file():
                return False
            path.write_bytes(picture.read_bytes())
            return True

        self.last_report_id = write_report(
            plugin_data_dir(), error_code="CW-PANEL-REPORT", message=panel_report_message(note, problems),
            tool="report_a_problem", log_path=log, grab_window=copy_picture,
            model_file="", version_info=self._versions(), screenshot_policy=POLICY)
        if self.last_report_id:
            lines.insert(1, f"Report id: {self.last_report_id}")
        text = "\n".join(lines)
        (folder / f"report-{stamp}.txt").write_text(text, encoding="utf-8")
        panel.QtWidgets.QApplication.clipboard().setText(text)
        if not self.last_report_id or not self._show_preview(note, picture):
            self.report_result.setText("Copied. Paste it into your assistant's chat" + (f" and attach the picture {picture.name} from {folder}." if picture.is_file() else ".")
                                       + (f" Or press Get help to send report {self.last_report_id} on cadwiz.app." if self.last_report_id else ""))

    def _help_desk(self) -> Any:
        from .feedback import HelpDesk
        from .session import plugin_data_dir

        return HelpDesk(plugin_data_dir())

    def _show_preview(self, note: str, picture: Path) -> bool:
        """Show exactly what Send would post -- the help desk's own preview, no network."""
        from .feedback import panel_feedback

        args = panel_feedback(note, self.last_report_id)
        try:
            shown = self._help_desk().send_feedback(**args)["preview"]
        except Exception:  # noqa: BLE001 - no preview, no Send: the copy-and-paste way still works
            return False
        bundle = shown.get("bundle", {})
        steps = bundle.get("trail", [])
        failed = sum(1 for step in steps if str(step.get("result", "")).startswith("failed"))
        found = bundle.get("versions", {})
        words = ["This goes privately to the CADWiz team (only they can read it):",
                 f"• Your note: {note or '(none)'}",
                 *(f"• The picture: {item}" for item in shown.get("attached", [])),
                 f"• The errors and what CADWiz was doing: the last {len(steps)} steps" + (f", {failed} of them failed" if failed else ""),
                 f"• Versions: CADWiz {found.get('cadwiz', '?')}, FreeCAD {found.get('freecad', '?')}",
                 "Your model file is not sent. Folder names and your user name are taken out."]
        self.report_preview_text.setText("\n".join(words))
        self.report_picture.clear()
        if picture.is_file():
            pixmap = self.panel.QtGui.QPixmap(str(picture))
            if not pixmap.isNull():
                self.report_picture.setPixmap(pixmap.scaledToWidth(240, self.panel.QtCore.Qt.SmoothTransformation))
        self._pending_send = args
        self.report_send.setEnabled(True)
        self.report_preview.show()
        self.report_result.setText("Check what will be sent, then press Send. (It's also copied, to paste into your assistant's chat.)")
        return True

    def cancel_report(self) -> None:
        self._pending_send = None
        self.report_preview.hide()
        self.report_result.setText(f"Not sent. The report stays on this computer ({self.last_report_id}).")

    def send_report(self) -> None:
        """The user pressed Send: that is the yes. cadwiz.app is asked on a background
        thread; a timer on the window thread collects the answer."""
        import threading

        args = self._pending_send
        if not args:
            return
        self.report_send.setEnabled(False)
        self.report_result.setText("Sending...")
        desk = self._help_desk()
        box: dict[str, Any] = {}

        def run() -> None:
            try:
                box["result"] = desk.send_feedback(**args, confirm=True)
            except Exception as error:  # noqa: BLE001 - shown as one plain sentence below
                box["result"] = {"ok": False, "sent": False, "say_to_founder": "It could not be sent; nothing was posted.",
                                 "detail_for_claude": f"{type(error).__name__}: {error}"}

        worker = threading.Thread(target=run, name="cadwiz-report-send", daemon=True)
        worker.start()
        timer = self.panel.QtCore.QTimer(self.report_preview)

        def collect() -> None:
            if worker.is_alive():
                return
            timer.stop()
            self._sent(box.get("result", {}))

        timer.timeout.connect(collect)
        timer.start(150)

    def _sent(self, result: dict[str, Any]) -> None:
        said = str(result.get("say_to_founder") or ("Sent." if result.get("sent") else "Not sent."))
        if result.get("sent"):
            self._pending_send = None
            self.report_preview.hide()
            self.report_result.setText(f"{said} Report {self.last_report_id}.")
        elif result.get("sign_in_url"):
            self.report_send.setEnabled(True)
            self.report_result.setText("Nothing is sent yet. The first time, cadwiz.app asks who you are: a sign-in page has opened "
                                       "in your browser. Enter your email, press the link in the email, then press Send again.")
        else:
            self.report_send.setEnabled(True)
            self.report_result.setText(said)

    @staticmethod
    def _versions() -> dict[str, str]:
        import platform

        from . import CADWIZ_VERSION

        freecad = ""
        with contextlib.suppress(Exception):
            freecad = ".".join(import_module("FreeCAD").Version()[:3])
        return {"cadwiz": CADWIZ_VERSION, "freecad": freecad or "unknown", "os": platform.platform(terse=True),
                "claude_desktop": "unknown"}

    def check_model_health(self) -> None:
        self.report_result.setText("Checking a disposable copy; your accepted model stays unchanged…")
        self.panel.QtWidgets.QApplication.processEvents()
        result = self.panel._call("model_health", {})
        health = result.get("health", {})
        handoff = result.get('handoff')
        if handoff:
            from ..ai_master.editability_report import plain_report
            self.report_result.setText(handoff['verification_status'] + ': ' + handoff['summary'] +
                                      '\nChecked copy and recipient instructions: ' + handoff['model_file'])
            QtWidgets = self.panel.QtWidgets
            dialog = QtWidgets.QDialog(self.page)
            dialog.setWindowTitle('CADWiz — part editability and handoff')
            layout = QtWidgets.QVBoxLayout(dialog)
            text = QtWidgets.QPlainTextEdit(dialog)
            text.setReadOnly(True)
            text.setPlainText(plain_report(handoff))
            layout.addWidget(text)
            copy = QtWidgets.QPushButton('Copy editing instructions', dialog)
            copy.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(text.toPlainText()))
            layout.addWidget(copy)
            close = QtWidgets.QPushButton('Close', dialog)
            close.clicked.connect(dialog.close)
            layout.addWidget(close)
            dialog.resize(700, 480)
            dialog.show()
            self.handoff_dialog = dialog
            return
        recovery = (" To make this editable, ask your assistant to reconstruct a separate native parametric copy using this model as the reference. Keep the original; its missing history cannot simply be switched on."
                    if health.get("level") in ("E0", "E1") else "")
        self.report_result.setText((f"{health.get('level', 'Unverified')}: save/reopen {'passed' if health.get('roundtrip') else 'failed'}. "
                                   f"Verified changes: {', '.join(health.get('changed_parameters', [])) or 'none'}. "
                                   + (f"Exception: {health['exception']}" if health.get('exception') else "") + recovery)
                                  if health else result.get("say_to_founder", "Health check did not finish."))

    def show_construction(self, show: bool) -> None:
        result = self.panel._call("construction_visibility", {"show": bool(show)})
        if result.get("ok"):
            self.construction.blockSignals(True)
            self.construction.setChecked(bool(show))
            self.construction.blockSignals(False)
        self.report_result.setText(result.get("note") or result.get("say_to_founder") or "Display updated.")

    def copy_ai_help(self) -> None:
        support = Path(__file__).resolve().parents[2] / "docs" / "CADWIZ-SUPPORT.md"
        text = ("Help me troubleshoot CADWiz. Read the version-matched support instructions below. "
                "Start with read-only checks, preserve my files and use my existing FreeCAD window.\n\n")
        try:
            text += support.read_text(encoding="utf-8")
        except OSError:
            text += "Run CADWiz Doctor from Settings. Do not assume installation, startup and AI connection are the same check."
        self.panel.QtWidgets.QApplication.clipboard().setText(text)
        self.report_result.setText("Support instructions copied. Paste them into your chosen assistant; nothing was sent.")

    def run_doctor(self) -> None:
        from .doctor import inspect
        from . import addon, CADWIZ_VERSION

        session = self.panel.session()
        user_data = None
        if session is not None:
            getter = getattr(session.app, "getUserAppDataDir", None)
            if callable(getter):
                user_data = Path(getter())
        runtime = None
        if session is not None:
            gui = import_module('FreeCADGui')
            bridge = self.panel.bridge()
            runtime = {'loaded_cadwiz_version': CADWIZ_VERSION,
                       'loaded_cadwiz_source': str(Path(addon.__file__).resolve().parents[4]),
                       'freecad_version': '.'.join(session.app.Version()[:3]),
                       'workbench_registered': 'CADWizWorkbench' in gui.listWorkbenches(),
                       'panel_open': self.panel.full.isVisible(),
                       'assistant_connected': bool(getattr(bridge, 'connected', False))}
        result = inspect(user_data, include_paths=True, runtime=runtime)
        lines = ["CADWiz Doctor — offline, read-only (local paths; review before sharing)",
                 json.dumps(result['runtime'], indent=2), *result["issues"]]
        for item in result["installations"]:
            lines.append(f"{item['directory']} — {item['version']} — {item['method']}")
            lines.extend(item["problems"])
        lines.append(f"Rollback records: {result['rollback_records']}")
        lines.append(result["next_action"])
        self.report_result.setText("\n".join(lines))

    def repair_installation(self) -> None:
        from . import CADWIZ_VERSION
        self.run_doctor()
        self.report_result.setText(self.report_result.text() + '\n\nRepair CADWiz: Save your work and quit FreeCAD completely. '
            f'Extract the complete {CADWIZ_VERSION} release ZIP. On Mac, run Install-CADWiz.command (or bash scripts/install_macos.sh). '
            'On Linux run bash scripts/install.sh with the selected FreeCAD Python. On Windows rerun Setup.exe. '
            'The Mac/Linux repair stages and verifies files, preserves old installations outside Mod, and prints a rollback manifest. '
            'It does not configure AI accounts. Restart FreeCAD, select CADWiz, verify its panel, then use Connect your AI. '
            'No repair runs while this FreeCAD window is open.')

    def get_help(self) -> None:
        from .error_report import load_report
        from .feedback import get_help_url
        from .session import plugin_data_dir

        versions = self._versions()
        report = load_report(plugin_data_dir(), self.last_report_id) if self.last_report_id else None
        url = get_help_url(freecad_version=versions["freecad"], os_name=versions["os"],
                           error_code=str((report or {}).get("error_code", "")), report_id=self.last_report_id if report else "")
        qt_gui = import_module("PySide.QtGui")
        qt_core = import_module("PySide.QtCore")
        qt_gui.QDesktopServices.openUrl(qt_core.QUrl(url))
        self.report_result.setText("cadwiz.app/feedback is open in your browser. You can attach the picture there.")


class ConceptsView:
    """"Choosing a design" on the Creating page (ORDER-2026-10-18-02 A): the
    newest round of up to three cards, earlier rounds one click away, Pick this,
    and Make it 3D -- the only way (besides telling Claude) a concept becomes 3D."""

    CARD_WIDTH = 250

    def __init__(self, panel: Any, parent: Any) -> None:
        from ...ai_freecad_core.cadwiz_screen.concepts import HONEST_LINE

        self.panel = panel
        QtWidgets = panel.QtWidgets
        self.widget = QtWidgets.QWidget(parent)
        self.widget.setObjectName("CADWiz_Concepts")
        column = QtWidgets.QVBoxLayout(self.widget)
        column.setContentsMargins(6, 6, 6, 6)
        self.title = QtWidgets.QLabel(self.widget)
        self.title.setProperty("role", "heading")
        self.title.setWordWrap(True)
        honest = QtWidgets.QLabel(HONEST_LINE, self.widget)
        honest.setObjectName("CADWiz_Concepts_Honest")
        honest.setWordWrap(True)
        honest.setStyleSheet("color: #5F6368;")
        column.addWidget(self.title)
        column.addWidget(honest)
        scroll = QtWidgets.QScrollArea(self.widget)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        # It shares the screen's place with the picture, so its minimum is the whole
        # panel's: 340 here made CADWiz 930 px tall at the least and cut page 1 off
        # on his screen (ORDER-2026-10-19-01). The cards scroll instead.
        scroll.setMinimumHeight(CONCEPTS_MIN_HEIGHT)
        holder = QtWidgets.QWidget(scroll)
        self.cards = QtWidgets.QHBoxLayout(holder)
        self.cards.setSpacing(10)
        self.cards.setAlignment(panel.QtCore.Qt.AlignTop)
        scroll.setWidget(holder)
        column.addWidget(scroll, 1)
        history = QtWidgets.QHBoxLayout()
        history.addWidget(QtWidgets.QLabel("Rounds:", self.widget))
        self.rounds_holder = QtWidgets.QHBoxLayout()
        history.addLayout(self.rounds_holder)
        history.addStretch(1)
        self.make_3d = QtWidgets.QPushButton("Make it 3D", self.widget)
        self.make_3d.setObjectName("CADWiz_Make_It_3D")
        self.make_3d.setProperty("role", "primary")
        self.make_3d.setToolTip("Tell your assistant you are happy with the picked design: it builds the 3D model on your next message")
        self.make_3d.clicked.connect(self.request_3d)
        history.addWidget(self.make_3d)
        column.addLayout(history)
        self.status = QtWidgets.QLabel(self.widget)
        self.status.setObjectName("CADWiz_Concepts_Status")
        self.status.setWordWrap(True)
        column.addWidget(self.status)
        self.seen_rounds = -1
        self.showing = 0

    def history(self) -> Any:
        return self.panel.screen().concepts

    def watch(self) -> bool:
        """True when Claude posted a new round since the last look (the panel then
        switches the screen to Choosing a design).

        Watched by the newest round's own time, not by the number of rounds: a new
        design starts its history again at round 1, so a trash can posted after a
        tennis ball left the count at 1 and the screen never switched (founder,
        2026-10-19: "I don't see the three options")."""
        rounds = self.history().rounds
        newest = (len(rounds), rounds[-1].utc, tuple(c.title for c in rounds[-1].cards)) if rounds else (0, "", ())
        action = getattr(self.history(), 'pending_action', None)
        receipt = (action.get('id') if action else None, getattr(self.history(), 'claimed_action', ''))
        if newest == self.seen_rounds:
            if receipt != getattr(self, 'seen_receipt', None):
                self.seen_receipt = receipt
                self.render()
            return False
        fresh = self.seen_rounds != -1 and bool(rounds)
        self.seen_rounds = newest
        self.seen_receipt = receipt
        self.showing = len(rounds)
        self.render()
        return fresh

    def render(self) -> None:
        panel = self.panel
        QtCore, QtGui, QtWidgets = panel.QtCore, panel.QtGui, panel.QtWidgets
        history = self.history()
        _clear(self.cards)
        _clear(self.rounds_holder)
        if not history.rounds:
            self.title.setText("No designs to choose from yet. Ask your assistant for ideas (“show me three concepts for a shelf bracket”).")
            self.make_3d.setEnabled(False)
            self.status.setText("")
            return
        round_ = history.rounds[self.showing - 1]
        self.title.setText(f"Choosing a design -- round {round_.number} of {len(history.rounds)}" + (f": {round_.note}" if round_.note else ""))
        for number, card in enumerate(round_.cards, start=1):
            frame = QtWidgets.QFrame()
            frame.setObjectName("CADWiz_Concept_Card")
            frame.setProperty("role", "section")
            frame.setFixedWidth(self.CARD_WIDTH)
            frame.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Maximum)
            col = QtWidgets.QVBoxLayout(frame)
            picture = QtWidgets.QLabel(frame)
            picture.setAlignment(QtCore.Qt.AlignCenter)
            pixmap = _picture(QtCore, QtGui, card.picture, self.CARD_WIDTH - 24)
            if pixmap is not None:
                picture.setPixmap(pixmap)
            else:
                picture.setText("(the picture could not be shown)")
            title = QtWidgets.QLabel(f"{number}. {card.title}", frame)
            title.setStyleSheet("font-weight: 700;")
            title.setWordWrap(True)
            source = QtWidgets.QLabel("A sketch" if card.kind == "sketch" else f"Found: {card.source}", frame)
            source.setWordWrap(True)
            licence = QtWidgets.QLabel(card.licence_line(), frame)
            licence.setWordWrap(True)
            three_d = QtWidgets.QLabel(card.three_d_line(), frame)
            three_d.setWordWrap(True)
            pick = QtWidgets.QPushButton("Picked" if round_.picked == number else "Pick this", frame)
            pick.setObjectName("CADWiz_Concept_Pick")
            pick.setCheckable(True)
            pick.setChecked(round_.picked == number)
            pick.clicked.connect(lambda _c=False, r=round_.number, k=number: self.pick(r, k))
            for widget in (picture, title, source, licence, three_d, pick):
                col.addWidget(widget)
            col.addStretch(1)
            self.cards.addWidget(frame)
        self.cards.addStretch(1)
        for other in history.rounds:
            button = QtWidgets.QPushButton(str(other.number))
            button.setCheckable(True)
            button.setChecked(other.number == self.showing)
            button.setToolTip(other.note or f"round {other.number}")
            button.clicked.connect(lambda _c=False, n=other.number: self.show_round(n))
            self.rounds_holder.addWidget(button)
        chosen = history.chosen()
        self.make_3d.setEnabled(chosen is not None)
        if history.make_3d:
            received = history.pending_action and history.claimed_action == history.pending_action.get('id')
            self.status.setText(f"3D request: “{history.make_3d['title']}”. " +
                                ("Received by your assistant connector; model work has not been verified yet." if received else
                                 "Saved locally, waiting for your assistant. Keep its design conversation open."))
        elif chosen is not None:
            received = history.pending_action and history.claimed_action == history.pending_action.get('id')
            self.status.setText(f"Picked option {chosen[0].picked}: “{chosen[1].title}” (round {chosen[0].number}). " +
                                ("Your assistant connector received this choice. " if received else "Choice saved; waiting for your assistant. ") +
                                "Press Make it 3D when ready to build.")
        else:
            self.status.setText("Pick the design you like, or tell your assistant what to change.")

    def show_round(self, number: int) -> None:
        self.showing = number
        self.render()

    def pick(self, round_number: int, card: int) -> None:
        self.history().pick(round_number, card)
        self.panel.screen().save_concepts()
        self.render()
        self.panel.wiz_player.activity()

    def request_3d(self) -> None:
        try:
            asked = self.history().request_3d()
        except ValueError as error:
            self.status.setText(str(error)[0].upper() + str(error)[1:] + ".")
            return
        self.panel.screen().save_concepts()
        self.render()
        if getattr(self.panel, 'build_progress', None) is not None:
            self.panel.show_screen(0)
            self.panel.build_progress.request()
        self.panel.flash(f"3D request saved: {asked['title']}. Waiting for your assistant.", self.panel.FOUNDER_BLUE, seconds=5.0)


def _picture(QtCore: Any, QtGui: Any, path: str, width: int) -> Any:
    pixmap = None
    if path.lower().endswith(".svg"):
        with contextlib.suppress(Exception):
            QtSvg = import_module("PySide.QtSvg")
            renderer = QtSvg.QSvgRenderer(path)
            if renderer.isValid():
                size = renderer.defaultSize()
                height = int(width * size.height() / max(1, size.width()))
                image = QtGui.QImage(width, max(1, height), QtGui.QImage.Format_ARGB32)
                image.fill(QtCore.Qt.white)
                painter = QtGui.QPainter(image)
                renderer.render(painter)
                painter.end()
                pixmap = QtGui.QPixmap.fromImage(image)
    if pixmap is None:
        pixmap = QtGui.QPixmap(path)
    if pixmap is None or pixmap.isNull():
        return None
    return pixmap.scaledToWidth(width, QtCore.Qt.SmoothTransformation)
