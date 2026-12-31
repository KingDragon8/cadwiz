# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""The plug-in's door into the founder's running FreeCAD (ORDER-2026-10-12-05).

A tiny HTTP server on 127.0.0.1 (never another machine). It listens only while the
user has the AI connection turned on (`runtime_control`, off until they press the
button in the CADWiz panel), and it refuses anything a web browser sends. Every request must carry the secret token written, with the port, to
`%LOCALAPPDATA%\\CADWiz\\plugin\\bridge.json` -- a file only the founder's own
account can read. A request is queued; FreeCAD's window thread runs it (FreeCAD
documents may only be touched there) from a short timer, and long work inside
it (the headless worker) keeps pumping the window, so FreeCAD keeps answering.

The MCP server (`server.py`, started by Claude Desktop) is the only client. It
says hello every 30 seconds, which is what the slim panel's connection light
reads ("Connected to Claude").
"""
from __future__ import annotations

import json
import os
import queue
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .session import plugin_data_dir
from .loopback_http import LoopbackHTTPServer, PrivateHandler
from .build_progress import MODEL_TOOLS, timing_key

#: How long after the last hello the panel still says "Connected to Claude".
CONNECTED_WITHIN_S = 90.0
#: How long one request may take before the client is told (the work goes on).
REQUEST_TIMEOUT_S = 1500.0  # Bounded adoption + edit workers may each need up to 600s.


def bridge_file(pid: int | None = None) -> Path:
    """One connection file per FreeCAD process, so a second FreeCAD (a test run)
    never takes over the founder's; the MCP server uses the newest one that answers."""
    return plugin_data_dir() / "bridges" / f"{pid or os.getpid()}.json"


def forget_closed_windows(folder: Path) -> None:
    """Remove the connection files of FreeCADs that crashed and could not do it themselves. Only CADWiz's
    own files, named after a process that has certainly ended."""
    from .server import _process_exited
    for path in folder.glob("*.json"):
        try:
            if path.stem.isdigit() and json.loads(path.read_text(encoding="utf-8")).get("pid") == int(path.stem) \
                    and _process_exited(int(path.stem)):
                path.unlink()
        except (OSError, ValueError, AttributeError):
            continue


def app_of(client: str) -> str:
    """Which AI app a hello came from: "chatgpt" for ChatGPT and its Codex app,
    else "claude" -- every client before ORDER-2026-10-19-02 was Claude Desktop."""
    name = client.lower().replace('_', ' ').replace('-', ' ')
    if "codex cli" in name:
        return "codex_cli"
    return "chatgpt" if any(word in name for word in ("chatgpt", "codex")) else "claude"


class Bridge:
    def __init__(self, call: Callable[[str, dict], dict], *, run_on_gui: Callable[[Callable[[], None]], None] | None = None,
                 port: int = 0, info_path: Path | None = None) -> None:
        self._call = call
        self._jobs: "queue.Queue[tuple[str, dict, dict, threading.Event]]" = queue.Queue()
        self._run_on_gui = run_on_gui
        self.token = ""
        self.info_path = info_path or bridge_file()
        self.last_hello = 0.0
        self.client = ""
        #: Each AI app's own last hello (ORDER-2026-10-19-02): Claude and ChatGPT
        #: can both be connected, each through its own copy of the MCP server.
        self.hellos: dict[str, float] = {}
        self.cad_success: dict[str, float] = {}
        self.busy = False
        self.cancel_requested = threading.Event()
        self.active_tool = ''
        self.active_started = 0.0
        self.active_timing_key = ''
        self.activity_id = 0
        self.activity_instance = secrets.token_hex(16)
        self.last_operation: dict = {}
        self.documents: list[dict[str, Any]] = []
        bridge = self

        class Handler(PrivateHandler):
            @property
            def token(self) -> str:
                return bridge.token

            def do_POST(self) -> None:  # noqa: N802
                if self.refused():
                    return
                body = self.body()
                if body is None:
                    return
                if self.path == "/hello":
                    from .runtime_control import access_error
                    denied = access_error()
                    if denied:
                        self.answer(denied, 403)
                        return
                    bridge.last_hello = time.time()
                    bridge.client = str(body.get("client", ""))
                    bridge.hellos[app_of(bridge.client)] = bridge.last_hello
                    self.answer({"ok": True, "freecad_pid": os.getpid(),
                                 "started_utc": bridge.identity["started_utc"],
                                 "instance_id": bridge.identity["instance_id"],
                                 "documents": bridge.documents})
                elif self.path == "/call":
                    tool, arguments = str(body.get("tool", "")), body.get("arguments") or {}
                    if not isinstance(arguments, dict):
                        self.send_error(400)
                        return
                    reply = bridge.submit(tool, arguments)
                    if reply.get("ok") and ((tool == "inspect_document" and reply.get("objects") and reply.get("document"))
                            or (tool in ("build_model", "edit_object") and (reply.get("health") or {}).get("level") == "E3")):
                        bridge.cad_success[app_of(str(body.get("client", "")))] = time.time()
                    self.answer(reply)
                else:
                    self.send_error(404)

        self._handler, self._port = Handler, port
        self._server: LoopbackHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port = 0
        self.identity = {"pid": os.getpid(), "instance_id": secrets.token_hex(16),
                         "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    # ---- lifecycle -------------------------------------------------------------------
    @property
    def listening(self) -> bool:
        return self._server is not None

    def start(self) -> "Bridge":
        """Let AI apps reach this FreeCAD. Until this is called, and after `close`,
        nothing listens: CADWiz's own panel uses the session directly."""
        if self._server is not None:
            return self
        self.token = secrets.token_urlsafe(24)
        self._server = LoopbackHTTPServer(("127.0.0.1", self._port), self._handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, name="cadwiz-plugin-bridge", daemon=True)
        self._thread.start()
        self.identity = {"port": self.port, "token": self.token, **{k: self.identity[k] for k in ("pid", "instance_id", "started_utc")}}
        self.info_path.parent.mkdir(parents=True, exist_ok=True)
        forget_closed_windows(self.info_path.parent)
        from .install_setup import atomic_write
        atomic_write(self.info_path, json.dumps(self.identity))
        if os.name != 'nt':
            self.info_path.chmod(0o600)
        return self

    def close(self) -> None:
        """Stop listening and remove the file that says where; the panel keeps working."""
        self.cancel_operations()
        self.last_hello, self.hellos = 0.0, {}
        server, self._server = self._server, None
        if server is None:
            return
        server.shutdown()
        server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)
        try:
            data = json.loads(self.info_path.read_text(encoding="utf-8"))
            if data.get("instance_id") == self.identity["instance_id"]:
                self.info_path.unlink()          # our own connection file, written above; never a founder file
        except (OSError, ValueError):
            pass

    def select_current(self) -> None:
        """Explicit Connect / Show action chooses this window, never a new GUI."""
        from .install_setup import atomic_write

        provider = getattr(self, 'document_provider', None)
        if provider:
            self.documents = provider()
        identity = {key: self.identity[key] for key in ("pid", "started_utc", "instance_id")}
        active = next((d for d in self.documents if d.get("active")), None)
        if active:
            identity["document"] = active
        atomic_write(self.info_path.parent.parent / "selected-window.json", json.dumps(identity))

    def stop(self) -> None:
        timer = getattr(self, 'timer', None)
        if timer is not None:
            timer.stop()
        self.close()

    @property
    def connected(self) -> bool:
        from .runtime_control import access_error
        if access_error():
            return False
        return time.time() - self.last_hello < CONNECTED_WITHIN_S

    def connected_to(self, app: str) -> bool:
        """Whether that AI app ("claude" or "chatgpt") said hello lately. The newest
        hello counts for its own app even if it never reached `hellos` (a witness
        setting `last_hello` directly, as the panel witnesses do)."""
        from .runtime_control import access_error
        if access_error():
            return False
        latest = self.hellos.get(app, 0.0)
        if app == app_of(self.client):
            latest = max(latest, self.last_hello)
        return time.time() - latest < CONNECTED_WITHIN_S

    def cad_ready_to(self, app: str) -> bool:
        return self.connected_to(app) and time.time() - self.cad_success.get(app, 0.0) < CONNECTED_WITHIN_S

    # ---- requests ----------------------------------------------------------------------
    def cancel_operations(self) -> None:
        """Cancel the active worker and reject queued work; never replay it on re-enable."""
        self.cancel_requested.set()
        while True:
            try:
                _tool, _arguments, box, done = self._jobs.get_nowait()
            except queue.Empty:
                break
            box['reply'] = {'ok': False, 'verification_status': 'CANCELLED',
                            'say_to_founder': 'Queued operation cancelled. Nothing was executed or replayed.'}
            done.set()

    def stop_if_cancelled(self) -> None:
        """Called again and again while work runs. Stops work an AI app asked for, once the
        user cancels it or turns the connection off. The panel's own buttons are the
        user's work: they never depend on the AI connection."""
        if not self.active_tool:
            return
        from .engineering_control import ControlError
        from .runtime_control import access_error
        if self.cancel_requested.is_set():
            raise ControlError('CANCELLED', 'The current operation was cancelled. The accepted model was preserved; no edit was replayed.')
        denied = access_error()
        if denied:
            raise ControlError('CANCELLED', denied['say_to_founder'] + ' The active worker was stopped; no edit was replayed.')

    def submit(self, tool: str, arguments: dict) -> dict:
        from .runtime_control import access_error
        denied = access_error()
        if denied:
            return denied
        if self._run_on_gui is None:            # headless and tests: run right here
            return self._call(tool, arguments)
        box: dict = {}
        done = threading.Event()
        self._jobs.put((tool, arguments, box, done))
        if not done.wait(REQUEST_TIMEOUT_S):
            return {"ok": False, "say_to_founder": "That is taking a long time; FreeCAD is still working on it. Ask me what state it's in in a minute."}
        return box.get("reply") or {"ok": False, "say_to_founder": "Something inside CADWiz went wrong on that step, so I stopped it there; nothing of yours was lost."}

    def drain(self) -> None:
        """Called on FreeCAD's window thread by a timer: run the waiting requests,
        one at a time (never re-entered while one runs)."""
        if self.busy:
            return
        provider = getattr(self, "document_provider", None)
        if provider:
            # Only the GUI thread reads FreeCAD objects. HTTP sees an immutable snapshot.
            try:
                self.documents = provider()
            except Exception:
                self.documents = []
        self.busy = True
        try:
            while True:
                try:
                    tool, arguments, box, done = self._jobs.get_nowait()
                except queue.Empty:
                    return
                from .runtime_control import access_error
                denied = access_error()
                if denied:
                    box['reply'] = denied
                    done.set()
                    continue
                self.cancel_requested.clear()
                self.activity_id += 1
                self.active_tool, self.active_started = tool, time.monotonic()
                self.active_timing_key = timing_key(tool, arguments) if tool in MODEL_TOOLS else ''
                try:
                    box["reply"] = self._call(tool, arguments)
                finally:
                    if tool in MODEL_TOOLS:
                        self.last_operation = {'id': self.activity_id, 'tool': tool,
                                               'run_id': timing_key('operation', {'instance': self.activity_instance,
                                                                                 'id': self.activity_id}),
                                               'ok': bool((box.get('reply') or {}).get('ok')),
                                               'timing_key': self.active_timing_key,
                                               'duration': max(0, time.monotonic() - self.active_started),
                                               'finished': time.monotonic()}
                    self.active_tool = ''
                    self.active_timing_key = ''
                    done.set()
        finally:
            self.busy = False


def start_in_freecad() -> Bridge | None:
    """CADWiz's session inside FreeCAD, for the panel (the workbench calls this once).
    Nothing listens for AI apps until `Bridge.start`. Returns None outside a FreeCAD with a window."""
    try:
        import FreeCAD
        import FreeCADGui
        from PySide import QtCore, QtWidgets
    except ImportError:
        return None
    from .session import PluginSession

    def pump() -> None:
        QtWidgets.QApplication.processEvents()
        bridge.stop_if_cancelled()

    session = PluginSession(app=FreeCAD, gui=FreeCADGui, pump=pump)
    bridge = Bridge(session.call, run_on_gui=lambda fn: fn())
    def documents():
        active = FreeCAD.ActiveDocument
        return [{"name": d.Name, "file": str(d.FileName or ""),
                 "active": d is active} for d in FreeCAD.listDocuments().values()]
    bridge.document_provider = documents
    bridge.documents = documents()
    bridge.session = session  # type: ignore[attr-defined]
    timer = QtCore.QTimer()
    timer.setInterval(100)
    timer.timeout.connect(bridge.drain)
    timer.start()
    bridge.timer = timer  # type: ignore[attr-defined]   # kept alive with the bridge
    return bridge
