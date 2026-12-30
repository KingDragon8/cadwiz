# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""CADWiz owns only its dock; explicit user workspace choices take precedence.

Visibility, collapse, dock area, width and floating geometry survive sessions.
Sketch and workbench transitions never reopen or rearrange the user's workspace.
"""
from __future__ import annotations

import contextlib
from importlib import import_module
from typing import Any

TOOLBAR_NAME = "CADWiz_Panel_Toolbar"
TASKS_DOCK = "Tasks"                # FreeCAD 1.1's Tasks panel (its dock is named by its title)
MODEL_DOCK = "Model"                # FreeCAD 1.1's Model panel (the tree)
DOCK_ALIASES = {TASKS_DOCK: ("Tasks", "Std_TaskView"), MODEL_DOCK: ("Model", "Std_ComboView", "Combo View")}
TASKS_MOVED_KEY = "tasks_moved_left"
TASKS_MOVE_DELAY_MS = 1500          # after FreeCAD has put back its own saved layout
STRIP_WIDTH = 124
FULL_MIN_WIDTH = 420
CAD_MIN_WIDTH = 360
CAD_MIN_HEIGHT = 200
PANEL_MAX_SHARE = 0.45
DEFAULT_FLOAT_SIZE = (1100, 900)
KEEP_HEIGHT_CHECKS_MS = (0, 150, 400, 900)


def usable_dock_width(requested: int, window_width: int) -> int:
    """A saved panel width must not swallow the native CAD workspace."""
    limit = max(FULL_MIN_WIDTH, int(window_width * PANEL_MAX_SHARE))
    return max(FULL_MIN_WIDTH, min(int(requested), limit))


def attach(dock: Any, panel: Any) -> "PanelHost":
    return PanelHost(dock, panel)


def on_screen(rect: tuple[int, int, int, int], screens: list[tuple[str, tuple[int, int, int, int]]], name: str,
              primary: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Where a popped-out window goes: its remembered place when the monitor it was
    on is still there and the window would still be mostly on it; otherwise the
    same size (shrunk to fit) in the middle of the main screen."""
    x, y, w, h = rect
    for screen_name, (sx, sy, sw, sh) in screens:
        if screen_name != name:
            continue
        overlap_w = max(0, min(x + w, sx + sw) - max(x, sx))
        overlap_h = max(0, min(y + h, sy + sh) - max(y, sy))
        if w > 0 and h > 0 and overlap_w * overlap_h >= 0.5 * w * h:
            return rect
    px, py, pw, ph = primary
    w, h = min(w or DEFAULT_FLOAT_SIZE[0], pw - 40), min(h or DEFAULT_FLOAT_SIZE[1], ph - 60)
    return (px + (pw - w) // 2, py + (ph - h) // 2, w, h)


class PanelHost:
    def __init__(self, dock: Any, panel: Any) -> None:
        self.dock = dock
        self.panel = panel
        self.QtCore = import_module("PySide.QtCore")
        self.QtGui = import_module("PySide.QtGui")
        self.QtWidgets = import_module("PySide.QtWidgets")
        self.settings: dict[str, Any] = panel.settings
        self.collapsed = False
        self.auto_collapsed = False
        self.width_before = int(self.settings.get("docked_width") or 0)
        self.window = dock.parent()
        self._keep_contents_visible(True)
        dock.setFeatures(dock.features() | self.QtWidgets.QDockWidget.DockWidgetFloatable | self.QtWidgets.QDockWidget.DockWidgetMovable
                         | self.QtWidgets.QDockWidget.DockWidgetClosable)
        dock.topLevelChanged.connect(self._top_level_changed)
        dock.dockLocationChanged.connect(lambda _area: self._viewport_guard.start() if hasattr(self, "_viewport_guard") else None)
        self._save_timer = self.QtCore.QTimer(panel.content)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(600)
        self._save_timer.timeout.connect(self.remember)
        dock.dockLocationChanged.connect(lambda _area: self._save_timer.start())
        self._filter = self._make_filter()
        dock.installEventFilter(self._filter)
        self._sketch = self.QtCore.QTimer(panel.content)
        self._sketch.setInterval(500)
        self._sketch.timeout.connect(self._watch_sketcher)
        # Kept for lifecycle compatibility; sketch transitions no longer own layout.
        self._viewport_guard = self.QtCore.QTimer(self.dock)
        self._viewport_guard.setSingleShot(True)
        self._viewport_guard.setInterval(150)
        self._viewport_guard.timeout.connect(self.protect_viewport)
        self.window.installEventFilter(self._filter)
        self.toolbar = self._ensure_toolbar()
        self.toolbar.setEnabled(True)
        with contextlib.suppress(Exception):
            self.window.workbenchActivated.connect(self._workbench_changed)
        self.QtCore.QTimer.singleShot(0, self.restore)
        app = self.QtWidgets.QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.remember)

    # ---- Tasks beside Model, CADWiz alone on the right ----------------------------------------
    def move_tasks_left(self) -> bool:
        """Compatibility entry point: native dock placement belongs to FreeCAD."""
        return False

    def _keep_contents_visible(self, full: bool) -> None:
        """The whole panel, not only its scrolling part, refuses to be narrower than its words;
        otherwise the edge of the window cut off the right side (FM-13)."""
        width = FULL_MIN_WIDTH if full else 0
        getattr(self.panel, "full_scroll", self.panel.full).setMinimumWidth(width)
        content = getattr(self.panel, "content", None)
        if content is not None and hasattr(content, "setMinimumWidth"):
            content.setMinimumWidth(width or 120)

    # ---- remembered size and place -----------------------------------------------------------
    def restore(self) -> None:
        if not getattr(self, 'active', True):
            return False
        area = self.settings.get("dock_area")
        if area in (1, 2, 4, 8):
            self.window.addDockWidget(self.QtCore.Qt.DockWidgetArea(area), self.dock)
        if self.settings.get("floating"):
            self.pop_out()
        elif self.width_before:
            self._resize_docked(self.width_before)
        if self.settings.get("collapsed"):
            self.collapse(remember_width=False)
        self.dock.setVisible(bool(self.settings.get("visible", True)))
        self._viewport_guard.start()

    def remember(self) -> None:
        dock = self.dock
        # isVisible is false for inactive tabs and minimized/hidden parents too.
        # isHidden tracks the dock's own explicit hide/close choice.
        self.settings["visible"] = not dock.isHidden()
        area = self.window.dockWidgetArea(dock)
        area_value = int(getattr(area, "value", area))
        if area_value in (1, 2, 4, 8):
            self.settings["dock_area"] = area_value
        self.settings["floating"] = bool(dock.isFloating())
        self.settings["collapsed"] = bool(self.collapsed and not self.auto_collapsed)
        if dock.isFloating() and not self.collapsed:
            geometry = dock.geometry()
            self.settings["float_geometry"] = [geometry.x(), geometry.y(), geometry.width(), geometry.height()]
            with contextlib.suppress(Exception):
                self.settings["float_screen"] = dock.screen().name()
        elif not dock.isFloating() and not self.collapsed and dock.width() > STRIP_WIDTH + 20:
            self.settings["docked_width"] = int(dock.width())
            self.width_before = int(dock.width())
        from .slim_panel import _save_settings

        _save_settings(self.settings)

    def _make_filter(self) -> Any:
        QtCore = self.QtCore
        host = self

        class Filter(QtCore.QObject):  # type: ignore[misc]
            def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802
                if _obj is host.dock and event.type() in (QtCore.QEvent.Show, QtCore.QEvent.Hide, QtCore.QEvent.Close):
                    host._save_timer.start()
                if event.type() in (QtCore.QEvent.Move, QtCore.QEvent.Resize):
                    host._save_timer.start()
                    if event.type() == QtCore.QEvent.Resize and hasattr(host, "_viewport_guard"):
                        host._viewport_guard.start()
                return False

        return Filter(self.dock)

    def _resize_docked(self, width: int) -> None:
        if width > STRIP_WIDTH + 20:
            width = usable_dock_width(width, self.window.width())
        with contextlib.suppress(Exception):
            self.window.resizeDocks([self.dock], [int(width)], self.QtCore.Qt.Horizontal)

    def protect_viewport(self) -> bool:
        """Recover unusable CAD space after startup, docking, or window resizing.

        Bounded layout repair, not continuous camera following. Valid manual
        navigation is left alone; fitting runs only when the view was squeezed.
        """
        if not getattr(self, 'active', True):
            return False
        try:
            mdi = self.window.findChild(self.QtWidgets.QMdiArea)
            if mdi is None:
                return False
            squeezed = mdi.width() < CAD_MIN_WIDTH or mdi.height() < CAD_MIN_HEIGHT
            changed = False
            with contextlib.suppress(Exception):
                available = self.window.screen().availableGeometry()
                frame = self.window.frameGeometry()
                if frame.height() > available.height():
                    # macOS can retain an oversized native zoomed frame after
                    # wrapped dock rows grow it. Leave zoom before requesting
                    # normal geometry; resize alone is ignored in that state.
                    if self.window.isMaximized() and not self.window.isFullScreen():
                        self.window.showNormal()
                        frame = self.window.frameGeometry()
                    decorations = max(0, frame.height() - self.window.height())
                    self.window.resize(self.window.width(), available.height() - decorations)
                    self.window.move(self.window.x(), available.y())
                    squeezed = True
                    changed = True
            if not self.dock.isFloating() and not self.collapsed:
                area = self.window.dockWidgetArea(self.dock)
                if area in (self.QtCore.Qt.TopDockWidgetArea, self.QtCore.Qt.BottomDockWidgetArea) and squeezed:
                    self.window.addDockWidget(self.QtCore.Qt.RightDockWidgetArea, self.dock)
                    changed = True
                width = usable_dock_width(self.dock.width(), self.window.width())
                if self.dock.width() > width + 8:
                    self._resize_docked(width)
                    self.width_before = width
                    self.settings["docked_width"] = width
                    self._save_timer.start()
                    changed = True
            mdi.setMinimumSize(CAD_MIN_WIDTH, CAD_MIN_HEIGHT)
            if squeezed:
                def frame_recovered_view():
                    from . import view_link
                    view = view_link.active_view(self.panel.gui())
                    if view is not None:
                        view.fitAll()
                        view.redraw()
                self.QtCore.QTimer.singleShot(0, frame_recovered_view)
            return changed or squeezed
        except Exception:
            return False

    # ---- pop out / dock back -------------------------------------------------------------------
    def toggle_floating(self) -> None:
        if self.dock.isFloating():
            self.dock_back()
        else:
            self.pop_out()

    def pop_out(self) -> None:
        if self.collapsed:
            self.expand()
        if not self.dock.isFloating():
            area = self.window.dockWidgetArea(self.dock)
            area_value = int(getattr(area, "value", area))
            if area_value in (1, 2, 4, 8):
                self.settings["dock_area"] = area_value
        self.dock.setFloating(True)
        screens = [(s.name(), _rect(s.availableGeometry())) for s in self.QtGui.QGuiApplication.screens()]
        primary = _rect(self.QtGui.QGuiApplication.primaryScreen().availableGeometry())
        remembered = tuple(self.settings.get("float_geometry") or ()) or (0, 0, *DEFAULT_FLOAT_SIZE)
        x, y, w, h = on_screen(remembered, screens, str(self.settings.get("float_screen") or ""), primary)  # type: ignore[arg-type]
        self.dock.setGeometry(x, y, w, h)
        self.dock.show()
        self.dock.raise_()
        self.panel.pop_button.setText("Dock back")
        self._save_timer.start()

    def dock_back(self) -> None:
        self.dock.setFloating(False)
        area = self.settings.get("dock_area", 2)
        if area not in (1, 2, 4, 8):
            area = 2
        self.window.addDockWidget(self.QtCore.Qt.DockWidgetArea(area), self.dock)
        self.panel.pop_button.setText("Pop out")
        if self.width_before and not self.collapsed:
            self._resize_docked(self.width_before)
        self._save_timer.start()

    def reset_layout(self) -> None:
        """Explicit recovery affects CADWiz only; other docks and documents stay intact."""
        if not getattr(self, 'active', True):
            return False
        self.settings["floating"] = False
        self.settings["collapsed"] = False
        if self.collapsed:
            self.expand()
        self.width_before = usable_dock_width(int(self.window.width() * 0.35), self.window.width())
        self.dock_back()
        self.dock.setMaximumWidth(16777215)
        self.dock.setMaximumHeight(16777215)
        self.dock.show()
        self.dock.raise_()
        self._resize_docked(self.width_before)
        self._viewport_guard.start()
        self.remember()

    def _top_level_changed(self, floating: bool) -> None:
        # Double-clicking the title bar docks or floats it (Qt does that itself).
        self.panel.pop_button.setText("Dock back" if floating else "Pop out")
        self._save_timer.start()
        if not floating:
            self._viewport_guard.start()

    # ---- collapse to the strip ---------------------------------------------------------------
    def collapse(self, auto: bool = False, remember_width: bool = True) -> None:
        if self.collapsed:
            return
        if remember_width and not self.dock.isFloating() and self.dock.width() > STRIP_WIDTH + 20:
            self.width_before = int(self.dock.width())
            self.settings["docked_width"] = self.width_before
        self.collapsed, self.auto_collapsed = True, auto
        self._keep_contents_visible(False)
        self.panel.show_collapsed(True)
        self.dock.setMaximumWidth(STRIP_WIDTH + 16)
        if self.dock.isFloating():
            self.dock.resize(STRIP_WIDTH, self.dock.height())
        else:
            self._resize_docked(STRIP_WIDTH)
        self._save_timer.start()

    def expand(self) -> None:
        if not self.collapsed:
            self.dock.show()
            self.dock.raise_()
            return
        self.collapsed = self.auto_collapsed = False
        # Widen first, then show the full screen: shown while still strip-narrow, its
        # rows of buttons wrapped tall and FreeCAD's window grew to fit them and never
        # shrank back -- page 1 then ran off the bottom of his screen (ORDER-2026-10-19-01).
        window = self.window
        height_before = window.height() if window is not None and not window.isMaximized() else 0
        self.dock.setMaximumWidth(16777215)
        if self.dock.isFloating():
            geometry = self.settings.get("float_geometry") or [0, 0, *DEFAULT_FLOAT_SIZE]
            self.dock.resize(int(geometry[2]), self.dock.height())
        else:
            self._resize_docked(self.width_before or 860)
        self._keep_contents_visible(True)
        self.panel.show_collapsed(False)
        self.dock.show()
        if not self.dock.isFloating():
            self._resize_docked(self.width_before or 860)
        if height_before:
            for delay in KEEP_HEIGHT_CHECKS_MS:          # the layout settles over several passes
                self.QtCore.QTimer.singleShot(delay, lambda: self._keep_height(height_before))
        self.panel.picture_signature = None
        self._save_timer.start()
        # A zoomed window has no height_before restoration. Always run the
        # bounded desktop guard after the expanded layout has settled.
        self._viewport_guard.start()

    def _keep_height(self, height: int) -> None:
        """Opening CADWiz never leaves FreeCAD's window taller than it was."""
        with contextlib.suppress(Exception):
            if self.window.height() > height and not self.window.isMaximized():
                self.window.resize(self.window.width(), height)

    def _watch_sketcher(self) -> None:
        """Sketch mode never changes an explicit visibility/collapse choice."""
        return

    # ---- the toolbar button, in every workbench ---------------------------------------------------
    def _ensure_toolbar(self) -> Any:
        window = self.window
        if window is None:
            return None
        existing = window.findChild(self.QtWidgets.QToolBar, TOOLBAR_NAME)
        if existing is not None:
            return existing
        toolbar = self.QtWidgets.QToolBar("CADWiz", window)
        toolbar.setObjectName(TOOLBAR_NAME)
        action = toolbar.addAction("CADWiz")
        action.setObjectName("CADWiz_Panel_Toggle")
        action.setToolTip("Bring back the CADWiz screen")
        with contextlib.suppress(Exception):
            frames = self.panel.wiz_player.frames
            if frames:
                action.setIcon(self.QtGui.QIcon(frames[9] if len(frames) > 9 else frames[0]))
        action.triggered.connect(self.bring_back)
        reset = toolbar.addAction("Reset CADWiz Layout")
        reset.setObjectName("CADWiz_Reset_Layout")
        reset.triggered.connect(self.reset_layout)
        window.addToolBar(toolbar)
        toolbar.show()
        return toolbar

    def bring_back(self) -> None:
        self.dock.show()
        if self.collapsed:
            self.expand()
        self.dock.raise_()

    def _workbench_changed(self, _name: Any = None) -> None:
        """FreeCAD owns workbench toolbar visibility and layout."""
        return


def _find_dock(window: Any, cls: Any, name: str) -> Any:
    for alias in DOCK_ALIASES[name]:
        found = window.findChild(cls, alias)
        if found is not None:
            return found
    return None


def _rect(geometry: Any) -> tuple[int, int, int, int]:
    return (int(geometry.x()), int(geometry.y()), int(geometry.width()), int(geometry.height()))
