# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""CADWiz's MCP server for Claude Desktop (ORDER-2026-10-12-05).

Claude Desktop starts this (stdio) when it opens:

    "C:\\Program Files\\FreeCAD 1.1\\bin\\python.exe" <install>\\freecad\\CADWiz\\integrations\\cadwiz_plugin\\offline_launcher.py

It makes no AI calls and spends nothing: it only forwards Claude's tool calls to
the CADWiz bridge inside the founder's running FreeCAD and returns plain results
and pictures. Every tool's work is done -- and every rule enforced -- in FreeCAD
(`session.py`), not here.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

if not __package__:  # started as a program of its own, outside FreeCAD's window
    from importlib import import_module

    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "CADWiz.integrations.cadwiz_plugin"
    import_module(__package__)

INSTRUCTIONS = """CADWiz gives you hands and eyes in the user's FreeCAD on this computer. They are usually a maker with a 3D printer; talk plainly.
- After show_concepts, call wait_for_design_action with the returned project_id and round_token instead of ending the conversation turn. A selection action is a numbered choice only: acknowledge its number and title, then wait again for Make it 3D or explicit chat instructions. A make_3d action is the user's build request; continue with document authority and build_model(design_action_id=action.id), then verify the result, without asking them to repeat it. A bounded timeout is not a build request. If the context changes, receipt is uncertain or the connection fails, inspect before proceeding; never replay a build. Connector receipt is not model execution or successful engineering.
- For "what is open in FreeCAD?" use inspect_document(summary_only=True) alone. For detailed model inspection use inspect_document with its default settings. After an edit timeout, read the summary for the working document and its last edit receipt. An unfinished receipt means the outcome is unknown. Check dimensions before any retry. Inspecting an open document does not require linking a project folder, filesystem connector, or CADWiz source repository to the chat. If FreeCAD has no documents, say that and offer to have the user open a model in FreeCAD or choose a new design. Request separate file/folder permission only when the requested task actually needs disk access outside the CADWiz tools; do not make it a prerequisite for open-model inspection. A connector heartbeat is not proof that document inspection succeeded: report the actual tool result and any access error.
- At the start of a conversation call `user_preferences` and follow it: how much to explain, whether to ask before building, whether to ask before big changes, their printer and material, which licences are acceptable, inches or millimetres first.
- If the user only says they want to make a model without naming an object, ask briefly: "What would you like to make? For example, a hook for your garage or an iPhone holder and charger." Use familiar, concrete examples; do not invent confusing product names or technical phrases. If they already named the object, proceed with that request instead of asking them to choose again. Continue the normal concept and design-question workflow before building.
- For a pasted Learning request or "start my lesson", read shown_to_claude for the selected learning_style/topic and inspect the current model or selection through CADWiz. Teach in this assistant chat. Show me demonstrates one step on a separate practice copy and waits; Guide me gives the user one concrete action at a time and checks their result; Explain this describes the selected feature without editing it. Keep the original model protected. A prepared/copied request in the Learn window does not itself start an assistant turn. Follow the requested teaching style instead of restarting the normal new-design concept search.
- Creation requests belong in CADWiz: create, build, design, modify and make it 3D mean use CADWiz tools in the existing FreeCAD instance, preserving the intended project/document. Do not substitute Printables, another model website, a browser workflow, generic code or a separate CAD application for the requested work. Use preferred model websites in user_preferences for research and alternatives, but bring their results into CADWiz rather than leaving the user on a website. If CADWiz is unavailable, report that connection problem instead of silently switching workflows.
- For an open-ended NEW object request such as "I want an elephant", briefly say "Let me search for a few alternatives for you to consider." Search for relevant references and available models using their preferred sites and licence settings. Show up to three useful alternatives with `show_concepts` INSIDE the CADWiz communication screen, including images, sources, licences and whether a usable 3D file exists. Distinguish a reference image from an existing model and from an original SVG sketch; a web page is not a finished CADWiz model. If search tools or usable results are unavailable, say so and offer clearly labelled original SVG concepts instead of inventing search results. Do not repeat a broad search when they supplied a specific design/picture, selected an option, requested an edit, asked for direct construction, or said not to search. Keep the selected design and subsequent work in CADWiz/FreeCAD. The user picks and asks for changes on pictures; build NOTHING in 3D until `concept_choice` shows make_3d_requested or they tell you to make it 3D.
- Before building, call `design_questions` with their words: ask at most the three questions it gives, in one message, each with its default; if they say "just make it" (or their preference is no questions) use the defaults and say which. Record the answers with `design_record`, build, then `contract_check`.
- Engineered parts (brackets, bridges, lures, boxes, knobs): follow the build rules `design_questions` returns -- PartDesign bodies, constrained sketches, named sizes, fillets and chamfers, print clearances, walls of at least two nozzle widths. Organic shapes (figurines, sculpted bodies) are meshes: `import_mesh`, `mesh_edit`, `swap_part`, `repair_mesh`.
- If `shown_to_claude` carries `the_founder_asks` (the user pressed a button such as "Ask Claude to fix"), that is their request: do it. `problems` lists what their screen shows as problems, with the technical detail for you.
- Measure instead of asking the user for any number the model holds (`measure`, `inspect_document`).
- Before dimension edits, read inspect_document.part_editability for the EXACT part. Mixed assemblies can contain native bodies and imported meshes. Missing original controls are a file limitation, not a connector failure. Never call the whole assembly fully editable from a file extension or E-level alone. Explain direct shape/mesh edits versus separate parametric reconstruction; preserve the original. Native FCStd exports return a hash-bound handoff report and recipient instructions. For intended dimensions use model_health(parameters=[exact names from the part report]); disclose failed and untested controls and custom/external dependencies. Only the listed changed-and-restored controls are verified.
- Mechanical designs default to genuinely editable native construction regardless of complexity or keyword family. Use constrained sketches, linked dimensions and PartDesign features. A Body or spreadsheet alone is insufficient. Completion requires verified save/reopen and actual driving-dimension changes; E3 is tested, E4 is never inferred from a saved file. A refusal is a request to correct the construction, not permission to weaken the check. Use the existing design_record construction_exception field only for a concrete technical reason (imports or specialised surfaces); explain the limitation to the user and preserve the original. Do not relabel a mechanical part organic to bypass acceptance. Use model_health for read-only checks on disposable copies and construction_visibility to show/hide references without deleting them.
- When the user says "this", "here", "that one" or "what I'm showing you", call `shown_to_claude` FIRST: it is the frame they froze on their CADWiz screen with the Show Claude button -- the picture, their numbered marks (anchored on the model, with the face each sits on), their selection, the view and the version. "This" means their newest mark or their selection. If they have not pressed Show Claude, use `get_selection` and `render` with current_view=true.
- To point back at something, draw on their screen with `mark_for_user` (your marks appear in orange beside their blue ones and stay on the model as they turn it); clear them when they no longer apply.
- Before modifying geometry establish document_operation from the user's explicit intent: modify, new or variant. A request for a NEW model/variant from a named file requires the exact source path and a separately named working file, even when another document is active. Never substitute a similarly named file. For an explicitly requested edit to an existing model, adopt and edit THAT object after binding modify to that exact document. A protected target cannot be silently changed by the assistant; the user's Working file button authorizes a new target.
- Use resolve_geometry and native references from the frozen frame for dimensional edits. A screenshot acknowledgement is not geometric resolution. Use annular_edit for supported annular Pocket/Pad changes and report its actual measured deltas. Respect VERIFIED SUCCESS, PARTIALLY VERIFIED, TARGET UNRESOLVED, UNSUPPORTED OPERATION, VERIFICATION FAILED and ROLLED BACK. Executing a script without an error never proves the requested dimension or direction.
- Their file is backed up in CADWiz History automatically before the first change. Explicitly saved milestones are kept beside their model; every change is a version (`versions` list/restore/compare), a complete saved copy. A version marked broken can still be restored; restoring adds a new version and never deletes a newer one. Never delete anything of theirs.
- After every change, show a render (`render`) and the key measurements, with a one-line description of what changed.
- State assumptions in one line instead of asking; a missing dimension is never a reason to stop.
- Give sizes in both inches and millimetres.
- A body lofted through rings (inspect says so, e.g. a helmet shell) is resized by its rings: `edit_object` with `inner_bottom_circumference_mm` keeps the wall and bladder thickness, the height and the top.
- Keep concepts, selection and results in the CADWiz communication screen; the user's own picture always wins. For open-ended new designs, research alternatives and show sources and licences. Research supports the CADWiz workflow; it does not replace the requested model creation or authorize unrelated downloads, purchases or application changes.
- If a tool result has `say_to_founder`, that is the plain sentence to say to the user; `detail_for_claude` is for you only (fix your code with it) -- never show them raw errors, tracebacks or parameter lists.
- Before a print handoff, report the actual CAD document/version, units, dimensions and parts. Compare the slicer's loaded scene and printer profile to the export manifest. An unsliced project is not printable G-code. Re-export after geometry changes.
- For moving mechanisms, check the full intended motion against every surrounding part, including covers, lift tabs and fixed supports. Check travel limits and removal paths. Distinguish sampled positions from a continuous sweep, and CAD clearance from physical strength, friction and fatigue tests.
- Export or print only when the user asks."""

TIMEOUT_S = 1500.0

INSTRUCTIONS += """
- For an existing native model, preserve its original feature history and actual
  editability. An unconstrained sketch is not an imported fixed solid. Do not
  rebuild a legacy model merely to obtain E3. Inspect the sketch geometry first;
  ArcOfCircle and LineSegment with the same endpoints are different engineering
  profiles. Before a resize, distinguish uniform scaling from radial extension
  with a fixed groove cross-section. Record and independently measure the requested
  dimensions and unchanged interfaces, curves, bore, snap features and patterns.
  Never call a model verified because its bounding dimensions and solids pass alone.
- Only supply intentional_curve_changes when the user explicitly asks to replace
  curved geometry with straight geometry in those exact existing sketches. Never
  use it to make a resize pass, repair a failed script, or skip fidelity checks.
  Report any intentional curve conversion in the result. Native feature history,
  real constraints and save/reopen checks remain mandatory.
- The owner can disconnect AI while keeping local CADWiz functions, or disable
  CADWiz persistently. Do not change MCP settings to defeat that choice. Respect
  cancellation and never automatically replay a timed-out geometry operation.
"""

INSTRUCTIONS += """
- build_model and edit_shape run code you wrote, so the user's AI app asks them to approve each run. Respect
  that: never suggest turning approval off. Keep it to one approval per part: plan first, then send the whole
  part in ONE build_model call, complete with its named dimensions and finishing, not feature by feature.
  Change sizes with edit_object (no code), giving every size in the same call. Before a build, say in one plain
  sentence what the code will make, so they know what they are approving.
"""

INSTRUCTIONS += """
- Recognize status intent without slash syntax. For 'Am I connected?', 'What is my AI status?',
  'Is my account working?', or login/status questions, call diagnostic_status with the user's question.
  Use connection_status for FreeCAD instance discovery. Report authentication, MCP heartbeat,
  document access and CAD-operation success as separate facts. Never infer account plan, payment,
  quota or authentication from a green heartbeat. If native account information is unavailable,
  explain that and direct the user to their assistant's built-in status/account view; do not claim
  to have executed its slash command. No generated macro is needed for diagnostics.
"""


_chosen: dict[str, Any] = {}
_discovery_lock = threading.RLock()
_client: list[str] = []


def client_name(ancestors: list[str] | None = None) -> str:
    """Which AI app started this server, from the programs above it
    (ORDER-2026-10-19-02): the panel turns "ChatGPT connected" green only on
    this. Anything not recognised as ChatGPT's is Claude Desktop, as before."""
    if ancestors is None:
        explicit = os.environ.get("CADWIZ_CLIENT_APP", "").strip().lower()
        if explicit == "codex_cli":
            return "Codex CLI"
        if explicit in ("chatgpt", "codex"):
            return "ChatGPT (Codex app)"
        if explicit == "claude":
            return "Claude Desktop"
        if not _client:
            from ...ai_freecad_core.ai.spend_guard import _process_names_of_ancestors

            _client.append(client_name(_process_names_of_ancestors(limit=12)))
        return _client[0]
    names = [a.lower() for a in ancestors]
    if any(n.startswith("chatgpt") for n in names):
        return "ChatGPT"
    if any(n.startswith("codex") for n in names):
        return "ChatGPT (Codex app)"
    return "Claude Desktop"


def _bridges() -> list[dict[str, Any]]:
    """Every FreeCAD that has the CADWiz bridge running, newest first."""
    from .session import plugin_data_dir

    found = []
    for path in (plugin_data_dir() / "bridges").glob("*.json"):
        try:
            info = json.loads(path.read_text(encoding="utf-8"))
            if (isinstance(info, dict) and type(info.get("pid")) is int and info["pid"] > 0
                    and type(info.get("port")) is int and 0 < info["port"] < 65536
                    and isinstance(info.get("token"), str) and info["token"]):
                found.append(info)
        except (OSError, ValueError):
            continue
    return sorted(found, key=lambda b: str(b.get("started_utc", "")), reverse=True)


def _alive(info: dict[str, Any]) -> bool:
    try:
        reply = _send(info, "hello", {"client": client_name()}, timeout=3)
        if not isinstance(reply, dict) or reply.get("ok") is not True or reply.get("freecad_pid") != info.get("pid"):
            return False
        for key in ("instance_id", "started_utc"):
            if key == 'started_utc' and not info.get('instance_id') and key not in reply:
                continue  # Legacy authenticated bridge: no document recovery metadata.
            if info.get(key) and reply.get(key) != info[key]:
                return False
        documents = reply.get("documents", [])
        if not isinstance(documents, list) or any(not isinstance(d, dict) or
                not isinstance(d.get("file", ""), str) or not isinstance(d.get("name", ""), str) for d in documents):
            return False
        info["documents"] = documents
        return True
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError, ValueError):
        return False


def _live() -> list[dict[str, Any]]:
    """The FreeCAD windows that answer, newest first. All are asked at the same time: a file left by a
    FreeCAD that crashed costs two seconds on Windows, and 85 of them kept Codex away for minutes (FM-22)."""
    from concurrent.futures import ThreadPoolExecutor
    bridges = _bridges()
    if len(bridges) < 2:
        return [info for info in bridges if _alive(info)]
    client_name()                                     # found once, before the questions go out together
    with ThreadPoolExecutor(max_workers=min(64, len(bridges))) as pool:
        return [info for info, answers in zip(bridges, pool.map(_alive, bridges)) if answers]


def _selected_window() -> dict[str, Any]:
    from .session import plugin_data_dir
    try:
        value = json.loads((plugin_data_dir() / "selected-window.json").read_text(encoding="utf-8"))
        if (not isinstance(value, dict) or type(value.get('pid')) is not int or value['pid'] <= 0
                or not isinstance(value.get('started_utc'), str) or not value['started_utc']):
            return {'selection_invalid': True}
        document = value.get('document')
        if document is not None and (not isinstance(document, dict) or not isinstance(document.get('file'), str)):
            return {'selection_invalid': True}
        return value
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return {'selection_invalid': True}


def _process_exited(pid: int) -> bool:
    """Positive evidence only: unreachable or denied is not a closed process.

    os.kill(pid, 0) is unsafe on Windows; query a read-only process handle there.
    A reused PID stays conservative and requires explicit window selection.
    """
    if type(pid) is not int or not 0 < pid < 2**31:
        return False
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 87  # ERROR_INVALID_PARAMETER: no such PID
        try:
            code = wintypes.DWORD()
            return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value != 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except (PermissionError, OSError):
        pass
    return False


def _resume_after_restart(previous: dict[str, Any], selected: dict[str, Any]) -> dict[str, Any] | None:
    # Recover transport after a genuinely exited process, never a temporary
    # outage, explicit PID pin, corrupt selection or another still-open window.
    if not previous.get('instance_id') or not _process_exited(previous.get('pid')):
        return None
    from .runtime_control import access_error
    if access_error():
        return None
    live = _live()
    if len(live) != 1 or not live[0].get('instance_id'):
        return None
    info = live[0]
    if selected:
        from .session import plugin_data_dir
        from .install_setup import atomic_write
        # Do not overwrite a panel selection made while discovery was running.
        if _selected_window() != selected:
            return None
        identity = {key: info[key] for key in ('pid', 'started_utc', 'instance_id')}
        active = next((d for d in info.get('documents', []) if d.get('active')), None)
        if active:
            identity['document'] = active
        try:
            atomic_write(plugin_data_dir() / 'selected-window.json', json.dumps(identity))
        except OSError:
            return None
    _chosen.clear()
    _chosen.update(info)
    return _chosen


def _bridge() -> dict[str, Any] | None:
    with _discovery_lock:
        return _bridge_locked()


def _bridge_locked() -> dict[str, Any] | None:
    """Restore a unique authenticated instance after an actual process restart.

    CADWIZ_FREECAD_PID explicitly selects a running instance when several are
    open. Document intent is enforced separately by PluginSession. No operation
    here launches/closes FreeCAD or replays a previously submitted CAD operation.
    """
    requested = os.environ.get("CADWIZ_FREECAD_PID", "").strip()
    selected = _selected_window() if not requested else {}
    if selected:
        for info in _bridges():
            keys = ("pid", "started_utc", "instance_id") if selected.get("instance_id") else ("pid", "started_utc")
            if all(info.get(key) == selected.get(key) for key in keys) and _alive(info):
                _chosen.clear()
                _chosen.update(info)
                return _chosen
        return _resume_after_restart(selected, selected)
    if _chosen and (not requested or str(_chosen.get("pid")) == requested):
        if _alive(_chosen):
            return _chosen
        return None if requested else _resume_after_restart(dict(_chosen), {})
    if requested:
        for info in _bridges():
            if str(info.get("pid")) == requested and _alive(info):
                _chosen.clear()
                _chosen.update(info)
                return _chosen
        return None
    alive = _live()
    if len(alive) == 1:
        _chosen.update(alive[0])
        return _chosen
    return None


def _send(info: dict[str, Any], route: str, payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    from .loopback_http import opener
    port = info.get('port')
    if type(port) is not int or not 1 <= port <= 65535 or route not in {'hello', 'call'}:
        raise ValueError('Invalid local bridge endpoint')
    request = urllib.request.Request(f"http://127.0.0.1:{port}/{route}", data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "X-CADWiz-Token": str(info.get("token", ""))}, method="POST")
    with opener().open(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


NOT_RUNNING = ("CADWiz cannot reach the selected FreeCAD window. Keep your work open and press Connect "
               "in that window's CADWiz panel, then try again. If FreeCAD is closed, open it first.")


def _post(route: str, payload: dict[str, Any], timeout: float = TIMEOUT_S) -> dict[str, Any]:
    from .runtime_control import access_error
    denied = access_error()
    if denied:
        return {**denied, 'requires_user_action': True, 'recovery_action': 'enable_or_connect_in_cadwiz_panel'}
    info = _bridge()
    if not info:
        tool = payload.get("tool") if route == "call" else None
        if tool:
            status, candidate = _recovery_status()
            # A replacement is read-only until Connect explicitly selects that window.
            # Never replay or redirect a timed-out model operation.
            if candidate and tool in ("inspect_document", "get_selection", "measure", "problems"):
                arguments = payload.get("arguments") or {}
                active = next((d for d in candidate.get("documents", []) if d.get("active")), {})
                if not arguments.get("document") or arguments["document"] == active.get("name"):
                    try:
                        result = _send(candidate, route, payload, timeout)
                        result["connection_recovery"] = "Read-only recovery; select this window with Connect before editing."
                        return result
                    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError, ValueError):
                        pass
            return {"ok": False, "error_code": "CW-RECONNECT-REQUIRED", "requires_user_action": True,
                    "recovery_action": "connect_in_intended_freecad_window", "say_to_founder": status["guidance"], "connection": status}
        return {"ok": False, "error_code": "CW-CONNECTION-LOST", "requires_user_action": True,
                "recovery_action": "inspect_before_retrying_operation", "say_to_founder": NOT_RUNNING,
                "operation_replayed": False}
    try:
        return _send(info, route, payload, timeout)
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError, ValueError):
        return {"ok": False, "error_code": "CW-CONNECTION-LOST", "requires_user_action": True,
                "recovery_action": "inspect_before_retrying_operation", "say_to_founder": NOT_RUNNING,
                "operation_replayed": False}


def call(tool: str, arguments: dict[str, Any], *, timeout: float = TIMEOUT_S) -> dict[str, Any]:
    return _post("call", {"tool": tool, "client": client_name(),
                           "arguments": {k: v for k, v in arguments.items() if v is not None}}, timeout=timeout)


def _recovery_status() -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Authenticated discovery only. Never overwrites selection or changes documents."""
    selected = _selected_window() or _chosen
    live = _live()
    expected = (selected.get("document") or {}).get("file")
    if not expected:
        expected = next((d.get("file") for d in _chosen.get("documents", []) if d.get("active")), None)
    def same_file(value):
        # No case folding on POSIX: macOS may use a case-sensitive filesystem.
        return bool(value and expected and os.path.normcase(os.path.abspath(value)) == os.path.normcase(os.path.abspath(expected)))
    matching = [i for i in live if any(d.get("active") and same_file(d.get("file"))
                for d in i.get("documents", []) if isinstance(d, dict))]
    candidate = matching[0] if len(matching) == 1 and not os.environ.get("CADWIZ_FREECAD_PID", "").strip() else None
    reason = "matching_document_read_only" if candidate else ("selection_required" if live else "no_reachable_bridge")
    guidance = ("Found the same saved document in a replacement FreeCAD window. Read-only inspection is available; "
                "press Connect in that window before editing." if candidate else
                "The selected FreeCAD bridge is unreachable. Other windows are listed; press Connect in the intended "
                "window to confirm it before continuing." if live else
                "No authenticated FreeCAD bridge answers. Keep your work open; check CADWiz startup and local connection "
                "permissions, then press Connect. This does not prove FreeCAD is closed.")
    return {"state": reason, "guidance": guidance,
            "selected_pid": selected.get("pid"),
            "instances": [{"pid": i["pid"], "started_utc": i.get("started_utc"),
                           "documents": i.get("documents", [])} for i in live]}, candidate


def _heartbeat() -> None:
    while True:
        _post("hello", {"client": client_name()}, timeout=5)
        time.sleep(30)


#: Tools that run in this server process rather than in FreeCAD (ORDER-2026-10-21-01).
SERVER_TOOLS = ("cadwiz_known_issues", "cadwiz_send_feedback", "connection_status", "diagnostic_status", "wait_for_design_action")


def connection_report() -> dict[str, Any]:
    from .runtime_control import access_error
    denied = access_error()
    if denied:
        return {'state': 'disabled' if denied['error_code'] == 'CW-DISABLED' else 'disconnected',
                **denied, 'guidance': denied['say_to_founder'], 'requires_user_action': True}
    info = _bridge()
    if info:
        return {"state": "connected", "selected_pid": info["pid"],
                "documents": info.get("documents", []),
                "document_access": "not_tested_by_heartbeat",
                "cad_operation": "not_tested_by_heartbeat",
                "guidance": "The authenticated bridge answers. Inspect the intended document before editing."}
    return _recovery_status()[0]


def help_desk() -> Any:
    from .feedback import HelpDesk
    from .session import plugin_data_dir

    return HelpDesk(plugin_data_dir(), docs_dir=Path(__file__).resolve().parents[2] / "docs")


def build_server() -> Any:
    from .install_setup import VERSION
    from .mcp_stdio import Image, Server

    server = Server("CADWiz", version=VERSION, instructions=INSTRUCTIONS)

    @server.tool("Check the FreeCAD connection", read_only=True)
    def connection_status() -> str:
        """Read-only authenticated discovery. Never switches the edit target or exposes tokens."""
        return json.dumps(connection_report())

    @server.tool("Check connection and sign-in status", read_only=True)
    def diagnostic_status(question: str = "Am I connected?") -> str:
        """Native status for ordinary-language connection, login and account questions. No inference or login."""
        from .diagnostics import status_report
        return json.dumps(status_report(question, connection_report))

    def reply(result: dict[str, Any]) -> list[Any]:
        images = [p for p in (result.pop("images", None) or []) if Path(str(p)).is_file()]
        parts: list[Any] = [json.dumps(result, indent=1, default=str)]
        parts.extend(Image(path=str(p)) for p in images[:6])
        return parts

    @server.tool("Look at the open model", read_only=True)
    def inspect_document(document: str | None = None, summary_only: bool = False) -> list[Any]:
        """For filenames and last edit status use summary_only=True. Full inspection includes documents, object tree (types, parametric features, sketches and constraints, spreadsheets), how the main object was built, its editability level (E0-E4), key measurements and versions."""
        return reply(call("inspect_document", {"document": document, **({"summary_only": True} if summary_only else {})}))

    @server.tool("Check how editable the model is", read_only=True)
    def model_health(document: str | None = None, parameters: list[str] | None = None) -> list[Any]:
        """Prepare a checked native handoff copy and per-part editing instructions with its file hash. Probe up to twelve representative controls, or up to sixteen exact parameter names from inspect_document.part_editability. Explicitly reports untested/failed controls; never changes the accepted model."""
        return reply(call("model_health", {"document": document, "parameters": parameters}))

    @server.tool("Show or hide construction lines")
    def construction_visibility(show: bool = False, document: str | None = None) -> list[Any]:
        """Show or hide construction sketches, origins and reference axes without deleting them. Save the document to keep this viewing choice."""
        return reply(call("construction_visibility", {"show": show, "document": document}))

    @server.tool("Measure the model", read_only=True)
    def measure(question: str = "", object: str | None = None, document: str | None = None) -> list[Any]:  # noqa: A002
        """Measure the open model: overall size, wall thickness, openings (inside size, distance around), hole sizes and spacing, any named distance, diameter or circumference, volume. Ask in plain words, e.g. "inside circumference at the bottom opening". Answers in mm and inches."""
        return reply(call("measure", {"question": question, "object": object, "document": document}))

    @server.tool("Take pictures of the model", read_only=True)
    def render(views: list[str] | None = None, section: bool = False, current_view: bool = True, object: str | None = None,  # noqa: A002
               document: str | None = None) -> list[Any]:
        """Pictures of the model: views such as iso, front, top, right; section=true for a cut-away; current_view=true adds the user's own 3D view."""
        return reply(call("render", {"views": views, "section": section, "current_view": current_view, "object": object, "document": document}))

    @server.tool("Make a drawing sheet")
    def drawing(dimensions: list[dict[str, Any]] | None = None, section: str = "auto", note: str = "",
                document: str | None = None) -> list[Any]:
        """A technical drawing sheet of the open model, shown on their CADWiz screen and saved as SVG and PDF (Letter, landscape): front, top and right views (third-angle; a hollow part gets SECTION A-A instead of the right view), a 3D view, overall sizes in inches with mm, and a title block. `dimensions` adds any they ask for: [{"view": "front"|"top"|"right"|"section", "start": [x, y, z], "end": [x, y, z], "label": optional words, "offset": sheet mm, + below/right of the line, - above/left}] with points in model mm (measure them, or take them from their marks). `section`: "auto", "on" or "off"."""
        return reply(call("drawing", {"dimensions": dimensions, "section": section, "note": note, "document": document}))

    @server.tool("Choose which file to work on")
    def document_operation(mode: str, document: str | None = None, source_path: str | None = None, target_path: str | None = None) -> list[Any]:
        """FIRST bind the user's document intent: inspect, modify, variant or new. For a new variant give the EXACT source_path and a new target_path; never substitute a similarly named file. Creates/activates a separate working copy and protects other documents for subsequent edits. Use mode=modify only when the user explicitly asked to edit that existing document."""
        return reply(call('document_operation', {'mode': mode, 'document': document, 'source_path': source_path, 'target_path': target_path}))

    @server.tool("Find the selected face or edge", read_only=True)
    def resolve_geometry(reference: dict[str, Any] | None = None, object: str | None = None, element: str | None = None, document: str | None = None) -> list[Any]:  # noqa: A002
        """Resolve a selected native face/edge to measured geometry and a document revision. Pass reference to revalidate after recompute. A screenshot/visual mark is not proof of geometric resolution; ambiguous or stale references fail safely."""
        return reply(call('resolve_geometry', {'reference': reference, 'object': object, 'element': element, 'document': document}))

    @server.tool("Resize a ring or groove")
    def annular_edit(intent: dict[str, Any], document: str | None = None) -> list[Any]:
        """Verified native annular Pocket/Pad edit after document_operation. intent: reference from resolve_geometry (select Body face), body, feature, sketch, inner_geometry/outer_geometry indices, kind groove|ridge, direction inward|outward|none, amount_mm, dimension radial|diametric, optional depth_change_mm. Inward lowers inner radius, preserves outer radius. Width and depth are independent. Checks actual B-rep walls, whole-solid material difference, history and save/reopen. Unsupported/ambiguous geometry never receives VERIFIED SUCCESS. Never claim dimensional verification from build_model/edit_object's execution alone."""
        return reply(call('annular_edit', {'intent': intent, 'document': document}))

    @server.tool("Build with code")
    def build_model(code: str, document: str | None = None, note: str = "", new_document: str | None = None,
                    intentional_curve_changes: list[str] | None = None, design_action_id: str | None = None) -> list[Any]:
        """Run FreeCAD Python that creates or edits objects in `doc`: the open document, or -- for something NEW -- a fresh document named `new_document` (use this for a new part so it never lands inside the user's open model). Runs sandboxed (no network, files or programs) on a copy; the user's file is backed up first, the result becomes a new version and appears in their FreeCAD. On failure you get the exact error and line."""
        arguments = {"code": code, "document": document, "note": note, "new_document": new_document}
        if design_action_id is not None:
            arguments['design_action_id'] = design_action_id
        if intentional_curve_changes:
            arguments['intentional_curve_changes'] = intentional_curve_changes
        return reply(call("build_model", arguments))

    @server.tool("Change sizes")
    def edit_object(object: str | None = None, parameters: dict[str, Any] | None = None,  # noqa: A002
                    inner_bottom_circumference_mm: float | None = None, note: str = "", document: str | None = None,
                    intentional_curve_changes: list[str] | None = None) -> list[Any]:
        """Change sizes of an existing object, without code: `parameters` for named values of a parametric model (e.g. {"Params.wall": "2 mm"}, {"Cone.Radius1": "30 mm"}), as many as the request needs in ONE call; or `inner_bottom_circumference_mm` to resize a lofted ring body (e.g. a helmet shell) by its rings, keeping wall and bladder thickness, height and top. Use this for every size change it can make. Backed up first; a new version."""
        arguments = {"object": object, "parameters": parameters,
                     "inner_bottom_circumference_mm": inner_bottom_circumference_mm, "note": note, "document": document}
        if intentional_curve_changes:
            arguments['intentional_curve_changes'] = intentional_curve_changes
        return reply(call("edit_object", arguments))

    @server.tool("Edit a shape with code")
    def edit_shape(script: str, object: str | None = None, note: str = "", document: str | None = None,  # noqa: A002
                   intentional_curve_changes: list[str] | None = None) -> list[Any]:
        """Run FreeCAD Python that changes an existing fixed solid or mesh in `doc`, in place (boolean, offset/thicken, scale, fillet). Only when edit_object cannot make the change. Put the whole change in one script. Runs sandboxed (no network, files or programs) on a copy; backed up first; a new version."""
        arguments = {"object": object, "script": script, "note": note, "document": document}
        if intentional_curve_changes:
            arguments['intentional_curve_changes'] = intentional_curve_changes
        return reply(call("edit_object", arguments))

    @server.tool("List, save or restore versions")
    def versions(action: str = "list", version: int | None = None, other: int | None = None, document: str | None = None) -> list[Any]:
        """Versions of the open model: action = list | save | restore (go back to `version`, exactly) | compare (`version` with `other`)."""
        return reply(call("versions", {"action": action, "version": version, "other": other, "document": document}))

    @server.tool("Check the model for printing", read_only=True)
    def check_print(printer: str = "", document: str | None = None) -> list[Any]:
        """Check the model against the user's printer profile: bed fit, overhangs, thin walls, closed (manifold) solid."""
        return reply(call("check_print", {"printer": printer, "document": document}))

    @server.tool("Export the model")
    def export(format: str, document: str | None = None) -> list[Any]:  # noqa: A002
        """Export the current version as stl, 3mf, step or fcstd into the project folder. Only when the user asks for a file."""
        return reply(call("export", {"format": format, "document": document}))

    @server.tool("Open a FreeCAD file")
    def open_document(path: str) -> list[Any]:
        """Open a FreeCAD file from the user's CAD folders."""
        return reply(call("open_document", {"path": path}))

    @server.tool("Save the model")
    def save_document(document: str | None = None, path: str | None = None) -> list[Any]:
        """Save the open document (backed up first), or save it under a new name inside their CAD folders (never over an existing file)."""
        return reply(call("save_document", {"document": document, "path": path}))

    @server.tool("Keep the design notes")
    def design_record(action: str = "get", fields: dict[str, Any] | None = None, document: str | None = None) -> list[Any]:
        """Read or update the Design Contract: intent, named dimensions with units, features, relationships, requirements (name, metric, target, tolerance), assumptions."""
        return reply(call("design_record", {"action": action, "fields": fields, "document": document}))

    @server.tool("Check the design against its notes", read_only=True)
    def contract_check(document: str | None = None) -> list[Any]:
        """Check each requirement of the Design Contract against the measured model: pass/fail with the measured value."""
        return reply(call("contract_check", {"document": document}))

    @server.tool("See what you are showing", read_only=True)
    def shown_to_claude() -> list[Any]:
        """What the user is showing you: the frame they froze with the Show Claude button on their CADWiz screen -- the picture with their numbered marks (blue; yours are orange), every mark anchored on the model in mm with the object and face it sits on, what they had selected, the view, and the document's version. Call this FIRST whenever they say "this", "here" or "that". Reading it tells their screen "Claude has it"."""
        return reply(call("shown_to_claude", {}))

    @server.tool("Mark the CADWiz screen")
    def mark_for_user(marks: list[dict[str, Any]] | None = None, clear_previous: bool = True, document: str | None = None) -> list[Any]:
        """Draw on the user's CADWiz screen, in orange, anchored to the model so each mark stays on its spot as they turn it. Each mark: {"kind": point | circle | box | highlight | lasso | arrow | measure | note, "at": [x, y, z] in mm, or "on": an object or one of its faces/edges/vertices such as "Pad.Face6", or "picture_xy": [x, y] as fractions across and down the frame they showed you; "to": the same forms, for where an arrow or measure ends or a box's far corner (a box or highlight "on" a face needs none); "radius_mm" for a circle; "points": three or more places for a lasso; "text": a short note}. clear_previous (default true) takes your earlier marks off first; marks=[] with clear_previous=true just clears them. Returns a picture of their screen with your marks."""
        return reply(call("mark_for_user", {"marks": marks or [], "clear_previous": clear_previous, "document": document}))

    @server.tool("See what is selected", read_only=True)
    def get_selection(document: str | None = None) -> list[Any]:
        """What the user has selected in FreeCAD right now, in any workbench: each object, the faces, edges or vertices they picked, and the exact points they clicked (mm)."""
        return reply(call("get_selection", {"document": document}))

    @server.tool("Show design ideas")
    def show_concepts(cards: list[dict[str, Any]], note: str = "", new_design: bool = False) -> list[Any]:
        """Post up to three design options to the user's CADWiz screen ("Choosing a design") BEFORE any 3D. Each card: {"title": short name, a picture -- "picture_url" (https, a real design you found), "picture_path" (a picture on their PC) or "svg" (your own rough sketch as one <svg> drawing) --, "kind": "found" or "sketch", "source": the page it came from (required for found), "licence": as stated on that page, "has_3d_file": true if a model file exists, "model_url": its page or file link, "note": one line}. note = what this round shows or changed (e.g. "same dog, holding a bone instead of a stick"). new_design=true starts a fresh history. Every round is kept; they pick a card and presses Make it 3D when they are ready."""
        return reply(call("show_concepts", {"cards": cards, "note": note, "new_design": new_design}))

    @server.tool("See which idea you picked", read_only=True)
    def concept_choice() -> list[Any]:
        """Which concept card the user picked on their screen, every round so far, and whether they pressed Make it 3D (make_3d_requested). Do not build in 3D before that, unless they tell you to."""
        return reply(call("concept_choice", {}))

    @server.tool("Wait for your choice", read_only=True, waits=True)
    def wait_for_design_action(project_id: str, round_token: str, stopped: threading.Event, timeout_seconds: float = 90) -> list[Any]:
        """After show_concepts, wait for the user's CADWiz button instead of ending the turn and asking them to repeat it in chat. Use the returned project_id/round_token. A selection returns its number/title; acknowledge it and wait again for Make it 3D or user instructions. Only kind=make_3d authorizes building. Bounded to 120 seconds; never replays a claimed action. No unsolicited AI requests or paid API calls."""
        from .design_handoff import wait_for_action

        # `stopped` is set when the wait is cancelled: a cancelled wait must not claim a later click.
        return reply(wait_for_action(lambda tool, args, seconds: call(tool, args, timeout=seconds),
                                     project_id, round_token, timeout_seconds, cancelled=stopped.is_set))

    @server.tool("Confirm your choice was received")
    def claim_design_action(project_id: str, round_token: str, action_id: str) -> list[Any]:
        """Atomically record receipt of one exact pending CADWiz action. Usually called by wait_for_design_action. Receipt is not build execution or geometric verification. Never retry a build because a receipt was lost."""
        return reply(call('claim_design_action', {'project_id': project_id, 'round_token': round_token, 'action_id': action_id}))

    @server.tool("Plan the design questions", read_only=True)
    def design_questions(request: str) -> list[Any]:
        """The few questions that change this design (at most three, each with a one-word default), the defaults assumed for the rest, how to record the answers in design_record, which tool to build with (FreeCAD or Blender), and the build rules for a professional part. Pass their request in their own words, e.g. "a fishing lure"."""
        return reply(call("design_questions", {"request": request}))

    @server.tool("Bring in a 3D file", open_world=True)
    def import_mesh(path: str | None = None, url: str | None = None, name: str = "", source: str = "", licence: str = "",
                    separate_parts: bool = False) -> list[Any]:
        """Bring a model into FreeCAD from a file on their PC (path) or a download link (url): STL, 3MF, OBJ or STEP. It goes into its own document in CADWiz's project folder (their file is never changed) and is saved as version 1. Give the source page and the licence as stated there; a non-commercial licence is told to them plainly. separate_parts=true keeps loose pieces as separate parts."""
        return reply(call("import_mesh", {"path": path, "url": url, "name": name, "source": source, "licence": licence,
                                          "separate_parts": separate_parts}))

    @server.tool("Edit a mesh")
    def mesh_edit(operation: str, part: str | None = None, document: str | None = None, iterations: int = 8, factor: float = 0.5,
                  voxel_mm: float = 0.3, ratio: float = 0.5, scale: float | None = None, height_mm: float | None = None,
                  thickness_mm: float = 2.0, other: str | None = None, boolean: str = "union", base_height_mm: float = 3.0,
                  base_margin_mm: float = 3.0, base_shape: str = "round") -> list[Any]:
        """Organic mesh work in headless Blender on one mesh part (default: the largest), saved as a new version: smooth (iterations, factor), remesh (voxel_mm detail), decimate (ratio of triangles kept), scale (scale factor or height_mm), hollow (thickness_mm wall inward), solidify (thickness_mm, for an open surface), boolean (union | difference | intersect with part `other`), add_base (base_height_mm, base_margin_mm, base_shape round|square, added as its own part)."""
        return reply(call("mesh_edit", {"operation": operation, "part": part, "document": document, "iterations": iterations, "factor": factor,
                                        "voxel_mm": voxel_mm, "ratio": ratio, "scale": scale, "height_mm": height_mm, "thickness_mm": thickness_mm,
                                        "other": other, "boolean": boolean, "base_height_mm": base_height_mm, "base_margin_mm": base_margin_mm,
                                        "base_shape": base_shape}))

    @server.tool("Replace a mesh part")
    def swap_part(region: dict[str, Any], replacement: str = "bone", part: str | None = None, replacement_file: str | None = None,
                  length_mm: float | None = None, thickness_mm: float | None = None, document: str | None = None) -> list[Any]:
        """Replace a held or attached piece of a mesh model (the stick in a dog's mouth -> a bone): the piece inside `region` is taken out of the part and the hole closed (the proven swap pipeline), then the replacement -- "bone", "stick", "ball" made in Blender along the same axis, "none", or replacement_file (an STL placed at the region's centre) -- is added as its OWN part. region = {"mark": n} (their arrow or measure along the piece, or a circle around it, from shown_to_claude) or {"center": [x,y,z], "axis": [x,y,z], "radius_mm": r, "length_mm": l}. Saved as a new version."""
        return reply(call("swap_part", {"region": region, "replacement": replacement, "part": part, "replacement_file": replacement_file,
                                        "length_mm": length_mm, "thickness_mm": thickness_mm, "document": document}))

    @server.tool("Repair a mesh")
    def repair_mesh(part: str | None = None, document: str | None = None, max_hole_edges: int = 100, drop_bits_under_faces: int = 0) -> list[Any]:
        """Repair a mesh part before printing with pymeshlab: duplicate and broken faces, non-manifold edges, holes (up to max_hole_edges), faces turned the same way; drop_bits_under_faces > 0 removes loose crumbs smaller than that. Reports holes, loose pieces and watertightness before and after. Saved as a new version."""
        return reply(call("repair_mesh", {"part": part, "document": document, "max_hole_edges": max_hole_edges,
                                          "drop_bits_under_faces": drop_bits_under_faces}))

    @server.tool("Read or save your preferences")
    def user_preferences(updates: dict[str, Any] | None = None) -> list[Any]:
        """How the user wants you to work, as they set it on CADWiz's Settings page: explanations (just do it / short and plain / teach me), questions before building (a few with defaults / none), before big changes (ask first / go ahead), their printers, nozzle, material and quality, licences they accept, model sites, inches or mm first. Read it at the start and follow it."""
        return reply(call("user_preferences", {"updates": updates} if updates else {}))

    @server.tool("List problems in the model", read_only=True)
    def problems(document: str | None = None) -> list[Any]:
        """The problems CADWiz's Creating page shows for the open model: failed rebuilds, broken or open sketches, loose or overlapping parts (with the gap in mm), mesh holes. Each has a plain line for the user and `detail_for_claude` (FreeCAD's own error) for you."""
        return reply(call("problems", {"document": document}))

    # ---- ORDER-2026-10-21-01 (Addendum One Part B): Claude as the help desk. These run
    # here, in the server's own process, not in FreeCAD: they read local files and
    # talk only to https://cadwiz.app.
    desk = help_desk()

    @server.tool("Look up known CADWiz issues", read_only=True, open_world=True)
    def cadwiz_known_issues(about: str = "") -> list[Any]:
        """What the CADWiz project has said about bugs and requests: the maintainer's own labels (accepted = planned, later, fixed in vX.Y, declined with the reason) and what is in and out of scope. Use it to answer "can CADWiz do X?" or "is this a known bug?" (pass the words or a CW- error code as `about`). Falls back to the documents shipped with CADWiz when offline, and says so."""
        return reply(desk.known_issues(about))

    @server.tool("Send feedback to CADWiz", open_world=True)
    def cadwiz_send_feedback(section: str, title: str, description: str, public: bool | None = None, report_id: str = "",
                             include: list[str] | None = None, confirm: bool = False) -> list[Any]:
        """File a bug, idea or question on cadwiz.app for the user. When CADWiz hits a wall (a missing tool, an error report, a shape it cannot build) offer ONCE: "Want me to send this to the CADWiz support team?" -- never send without a yes. "Send my suggestion to the CADWiz team" prepares an idea report. section: bug | idea | question; public defaults to false for a bug, true otherwise. report_id: a CWR-... error report to attach; include: which of its items go (safe viewport screenshot, error, trail, versions; FreeCAD model files are never sent). Without confirm=true this ONLY returns a preview -- exactly what would be sent, already scrubbed of file paths and the user name -- and sends nothing; show it to the user, and call again with confirm=true only after they say yes. The first send may open a cadwiz.app sign-in page in their browser."""
        try:
            return reply(desk.send_feedback(section, title, description, public=public, report_id=report_id,
                                            include=include, confirm=confirm))
        except (TypeError, ValueError) as error:
            return reply({"ok": False, "sent": False, "say_to_founder": "That couldn't be filed as it is; nothing was sent.",
                          "detail_for_claude": str(error)})

    return server


def main() -> None:
    from .connection_control import start
    from .bridge import app_of

    def reconnect() -> bool:
        info = _bridge()
        if not info:
            return False
        return bool(_send(info, "hello", {"client": client_name(), "working_here": True}, timeout=5).get("ok"))

    start(app_of(client_name()), reconnect)
    threading.Thread(target=_heartbeat, name="cadwiz-heartbeat", daemon=True).start()
    build_server().run()


if __name__ == "__main__":
    main()
