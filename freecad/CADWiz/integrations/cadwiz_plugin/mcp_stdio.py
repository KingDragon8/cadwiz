# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (C) 2026 Steve Gregerson / WizLabs
"""A small Model Context Protocol server over standard input and output, using only
Python's own library, so CADWiz needs no other package.

It covers what CADWiz uses: tools that take named values and return text and
pictures. One JSON message per line, as the protocol's stdio transport asks.
Anything that is not such a message ends the connection.
"""
from __future__ import annotations

import base64
import json
import queue
import re
import sys
import threading
import types
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
#: A message longer than this is not a CADWiz request.
MAX_MESSAGE_BYTES = 32 * 1024 * 1024
_PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
_JSON = {str: "string", int: "integer", float: "number", bool: "boolean"}


class BadArguments(ValueError):
    """The caller's values do not fit the tool."""


@dataclass(frozen=True)
class Image:
    """A picture file to return beside the text."""

    path: str

    def content(self) -> dict[str, Any]:
        mime = _PICTURES.get(Path(self.path).suffix.lower(), "application/octet-stream")
        return {"type": "image", "data": base64.b64encode(Path(self.path).read_bytes()).decode("ascii"), "mimeType": mime}


def _choices(hint: Any) -> tuple[Any, ...]:
    if typing.get_origin(hint) in (typing.Union, types.UnionType):
        return typing.get_args(hint)
    return (hint,)


def _schema(hint: Any) -> dict[str, Any]:
    options = _choices(hint)
    if len(options) > 1:
        return {"anyOf": [_schema(option) for option in options]}
    if hint is Any:
        return {}
    if hint in (None, type(None)):
        return {"type": "null"}
    if hint in _JSON:
        return {"type": _JSON[hint]}
    origin, inner = typing.get_origin(hint) or hint, typing.get_args(hint)
    if origin is list:
        return {"type": "array", "items": _schema(inner[0]) if inner else {}}
    if origin is dict:
        return {"type": "object", "additionalProperties": True}
    raise TypeError(f"No JSON form for {hint!r}")


def _fit(value: Any, hint: Any, name: str) -> Any:
    """`value` as `hint`, accepting the harmless variations AI apps send ("3" for 3,
    a list or object written out as text); otherwise BadArguments."""
    options = _choices(hint)
    if hint is Any or (value is None and type(None) in options):
        return value
    if isinstance(value, str) and str not in options:
        try:
            value = json.loads(value)
        except ValueError:
            raise BadArguments(f"{name}: that text is not a value this tool can use") from None
        if value is None and type(None) in options:
            return None
    for option in options:
        origin, inner = typing.get_origin(option) or option, typing.get_args(option)
        if origin is bool and isinstance(value, bool):
            return value
        if isinstance(value, bool):
            continue
        if origin is int and (isinstance(value, int) or (isinstance(value, float) and value.is_integer())):
            return int(value)
        if origin is float and isinstance(value, (int, float)):
            return float(value)
        if origin is str and isinstance(value, str):
            return value
        if origin is dict and isinstance(value, dict):
            return value
        if origin is list and isinstance(value, list):
            return [_fit(item, inner[0], f"{name}[{index}]") if inner else item for index, item in enumerate(value)]
    raise BadArguments(f"{name}: expected {' or '.join(str(_schema(o).get('type', 'any')) for o in options)}, got {type(value).__name__}")


@dataclass
class Tool:
    name: str
    run: Callable[..., Any]
    description: str
    title: str
    annotations: dict[str, Any]
    #: Waits for the user, so it runs beside the other tools instead of holding them up.
    waits: bool = False
    hints: dict[str, Any] = field(default_factory=dict)
    defaults: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        import inspect

        hints = typing.get_type_hints(self.run)
        for name, parameter in inspect.signature(self.run).parameters.items():
            if self.waits and name == "stopped":
                continue
            self.hints[name] = hints[name]
            if parameter.default is not parameter.empty:
                self.defaults[name] = parameter.default

    def describe(self) -> dict[str, Any]:
        properties = {}
        for name, hint in self.hints.items():
            properties[name] = _schema(hint)
            if name in self.defaults:
                properties[name]["default"] = self.defaults[name]
        schema: dict[str, Any] = {"type": "object", "properties": properties}
        required = [name for name in self.hints if name not in self.defaults]
        if required:
            schema["required"] = required
        return {"name": self.name, "title": self.title, "description": self.description, "inputSchema": schema,
                "annotations": {"title": self.title, **self.annotations}}

    def arguments(self, given: Any) -> dict[str, Any]:
        if not isinstance(given, dict):
            raise BadArguments("the values must be named")
        unknown = sorted(set(given) - set(self.hints))
        if unknown:
            raise BadArguments(f"this tool has no {', '.join(unknown)}; it takes {', '.join(self.hints) or 'nothing'}")
        missing = [name for name in self.hints if name not in self.defaults and name not in given]
        if missing:
            raise BadArguments(f"{', '.join(missing)} required")
        return {name: _fit(value, self.hints[name], name) for name, value in given.items()}


def _content(result: Any) -> list[dict[str, Any]]:
    parts = result if isinstance(result, list) else [result]
    return [part.content() if isinstance(part, Image) else {"type": "text", "text": part if isinstance(part, str) else json.dumps(part, default=str)}
            for part in parts]


class Server:
    def __init__(self, name: str, *, version: str, instructions: str = "") -> None:
        self.name, self.version, self.instructions = name, version, instructions
        self.tools: dict[str, Tool] = {}
        self._out: Any = None
        self._write_lock = threading.Lock()
        self._jobs: "queue.Queue[tuple[Any, Tool, dict, threading.Event]]" = queue.Queue()
        self._running: dict[str, threading.Event] = {}

    def tool(self, title: str, *, read_only: bool = False, open_world: bool = False, waits: bool = False) -> Callable[[Callable], Callable]:
        """Register a function. `read_only` tells the AI app that the tool changes nothing."""

        def register(run: Callable) -> Callable:
            self.tools[run.__name__] = Tool(
                run.__name__, run, re.sub(r"\s*\n\s*", "\n", (run.__doc__ or "").strip()), title,
                {"readOnlyHint": read_only, "openWorldHint": open_world, **({} if read_only else {"destructiveHint": False})}, waits)
            return run

        return register

    # ---- one call -------------------------------------------------------------------
    def call(self, name: str, given: Any, stopped: threading.Event | None = None) -> dict[str, Any]:
        tool = self.tools.get(name)
        if tool is None:
            return {"content": _content(f"Unknown tool: {name}"), "isError": True}
        try:
            values = tool.arguments(given)
            if tool.waits:
                values["stopped"] = stopped or threading.Event()
            return {"content": _content(tool.run(**values)), "isError": False}
        except Exception as error:  # noqa: BLE001 - every failure is an answer, never a dead connection
            return {"content": _content(f"Error executing tool {name}: {error}"), "isError": True}

    # ---- messages ---------------------------------------------------------------------
    def _send(self, message: dict[str, Any]) -> None:
        data = json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False).encode("utf-8", "replace") + b"\n"
        with self._write_lock:
            self._out.write(data)
            self._out.flush()

    def _finish(self, ident: Any, tool: Tool, given: Any, stopped: threading.Event) -> None:
        try:
            if not stopped.is_set():
                result = self.call(tool.name, given, stopped)
                if not stopped.is_set():        # a cancelled request gets no answer
                    self._send({"id": ident, "result": result})
        except OSError:
            pass                                # the AI app closed the connection
        finally:
            self._running.pop(json.dumps(ident), None)

    def _work(self) -> None:
        """Ordinary tools run one at a time, in the order asked: they share one model."""
        while True:
            self._finish(*self._jobs.get())

    def _handle(self, message: Any) -> None:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise ValueError("not a protocol message")
        method, ident, params = message.get("method"), message.get("id"), message.get("params") or {}
        if method is None:
            return                              # an answer; CADWiz asks the app nothing
        if not isinstance(params, dict):
            raise ValueError("not a protocol message")
        if "id" not in message:
            if method == "notifications/cancelled":
                running = self._running.get(json.dumps(params.get("requestId")))
                if running is not None:
                    running.set()
            return
        if method == "initialize":
            asked = params.get("protocolVersion")
            self._send({"id": ident, "result": {
                "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": self.name, "version": self.version}, "instructions": self.instructions}})
        elif method == "ping":
            self._send({"id": ident, "result": {}})
        elif method == "tools/list":
            self._send({"id": ident, "result": {"tools": [tool.describe() for tool in self.tools.values()]}})
        elif method == "tools/call":
            name, given = params.get("name"), params.get("arguments")
            tool = self.tools.get(name) if isinstance(name, str) else None
            if tool is None:
                self._send({"id": ident, "result": self.call(str(name), {})})
                return
            job = (ident, tool, {} if given is None else given, threading.Event())
            self._running[json.dumps(ident)] = job[3]
            if tool.waits:
                threading.Thread(target=self._finish, args=job, name="cadwiz-wait", daemon=True).start()
            else:
                self._jobs.put(job)
        else:
            self._send({"id": ident, "error": {"code": -32601, "message": f"CADWiz does not offer {method}"}})

    def run(self, source: Any = None, out: Any = None) -> None:
        """Serve until the AI app closes the connection."""
        source = source or sys.stdin.buffer
        self._out = out or sys.stdout.buffer
        if out is None:
            sys.stdout = sys.stderr             # nothing else may write into the conversation
        threading.Thread(target=self._work, name="cadwiz-tools", daemon=True).start()
        try:
            while line := source.readline(MAX_MESSAGE_BYTES + 1):
                if not line.strip():
                    continue
                try:
                    if len(line) > MAX_MESSAGE_BYTES:
                        raise ValueError("too long")
                    message = json.loads(line)
                    for one in message if isinstance(message, list) else [message]:
                        self._handle(one)
                except (ValueError, RecursionError) as error:
                    print(f"CW-CONNECTION: closed, because the AI app sent something that is not a request ({error}).", file=sys.stderr)
                    return
        except OSError:
            pass
        finally:
            for stopped in list(self._running.values()):
                stopped.set()
