# SPDX-License-Identifier: LGPL-2.1-or-later
"""Offline runtime discovery and narrowly scoped, reversible assistant setup.

No network access. No settings writes without an explicit connect action.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import tomllib
from pathlib import Path

VERSION = "1.2.4"


def plain(error: object) -> tuple[str, str]:
    """(what the user reads, the support code). A code is never shown as the message."""
    text = str(error).strip()
    found = re.match(r"(CW-[A-Z0-9-]+):\s*(.+)", text, re.S)
    if found:
        return found[2], found[1]
    return ("CADWiz couldn't finish that step. Your models were not touched. Try again. If it happens again, "
            "open Help & Support and choose Report a problem."), text


def data_dir() -> Path:
    if os.environ.get("CADWIZ_SETUP_DIR"):
        return Path(os.environ["CADWIZ_SETUP_DIR"])
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "CADWiz"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/CADWiz"
    xdg = os.environ.get("XDG_DATA_HOME", "")
    base = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".local/share"
    return base / "CADWiz"


def config_path() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "config.toml"


def atomic_write(path: Path, text: str) -> None:
    if path.is_symlink():
        raise ValueError("CW-SETUP-LINK: This settings file is a link to another file, so CADWiz left it alone. Open Settings, Advanced: manual connection settings, to connect by hand.")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists():
            shutil.copymode(path, name)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def record_runtime(addon: Path, python: Path, freecad_version: str) -> dict:
    addon, python = addon.resolve(), python.resolve()
    if not python.is_file() or not (addon / "integrations/cadwiz_plugin/server.py").is_file():
        raise ValueError("CW-SETUP-RUNTIME: FreeCAD's Python or CADWiz connector was not found. Open FreeCAD again.")
    info = {"version": VERSION, "python": str(python), "addon": str(addon), "freecad_version": freecad_version}
    image = os.environ.get("APPIMAGE", "")
    if sys.platform.startswith("linux") and Path(image).is_file() and python.is_relative_to(Path(os.environ.get("APPDIR") or "/nowhere").resolve()):
        info["appimage"] = image        # its Python moves to a new folder at every start; the file itself stays
    atomic_write(data_dir() / "runtime.json", json.dumps(info, indent=2))
    return info


def runtime() -> dict:
    try:
        info = json.loads((data_dir() / "runtime.json").read_text(encoding="utf-8"))
        if not Path(info["python"]).is_file() or not Path(info["addon"]).is_dir():
            raise ValueError()
        return info
    except (OSError, ValueError, KeyError):
        raise ValueError("CW-SETUP-RUNTIME: CADWiz has no usable FreeCAD connection runtime in this user's data folder. "
                         "Keep FreeCAD open and check Connect your AI in CADWiz. "
                         "A sandboxed FreeCAD installation may need a host-accessible runtime.") from None


def server_values(info: dict) -> dict:
    image = info.get("appimage")
    return {"command": image or info["python"],
            "args": [*(["python"] if image else []), str(Path(info["addon"]) / "integrations/cadwiz_plugin/offline_launcher.py")],
            "env": {"CADWIZ_CLIENT_APP": "codex_cli" if info.get("client_app") == "codex_cli" else "chatgpt"}, "startup_timeout_sec": 60, "tool_timeout_sec": 180}


def _blocks(text: str) -> tuple[str, str]:
    """Remove only headers that TOML itself identifies as CADWiz's tables."""
    parsed = tomllib.loads(text)
    lines = text.splitlines(keepends=True)
    spans = []
    start, owned = 0, False
    for index, line in enumerate(lines):
        if not re.match(r"^\s*\[", line):
            continue
        try:
            header = tomllib.loads(line)
        except tomllib.TOMLDecodeError:
            continue
        if owned:
            spans.append((start, index))
        owned = "cadwiz" in header.get("mcp_servers", {})
        start = index
    if owned:
        spans.append((start, len(lines)))
    if "cadwiz" in parsed.get("mcp_servers", {}) and not spans:
        raise ValueError("CW-SETUP-FORMAT: CADWiz is already listed in Codex in a way it can't safely change. In Codex, open Settings, MCP servers, remove CADWiz, then press Connect again.")
    selected = {i for a, b in spans for i in range(a, b)}
    return ("".join(line for i, line in enumerate(lines) if i not in selected),
            "".join(line for i, line in enumerate(lines) if i in selected))


def entry(info: dict) -> str:
    values = server_values(info)
    return ("\n[mcp_servers.cadwiz]\ncommand = " + json.dumps(values["command"]) +
            "\nargs = " + json.dumps(values["args"]) +
            '\nstartup_timeout_sec = 60\ntool_timeout_sec = 180\n\n[mcp_servers.cadwiz.env]\nCADWIZ_CLIENT_APP = '
            + json.dumps(values['env']['CADWIZ_CLIENT_APP']) + '\n')


def connect(info: dict, path: Path | None = None) -> Path:
    target = path or config_path()
    if target.is_symlink():
        raise ValueError("CW-SETUP-LINK: The Codex settings file is a link to another file, so CADWiz left it alone. Open Settings, Advanced: manual connection settings, to connect by hand.")
    before = target.read_text(encoding="utf-8-sig") if target.exists() else ""
    other, previous = _blocks(before)
    after = other.rstrip() + entry(info)
    desired = tomllib.loads(after)["mcp_servers"]["cadwiz"]
    if tomllib.loads(before).get("mcp_servers", {}).get("cadwiz") == desired:
        return target
    backups = data_dir() / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = str(time.time_ns())
    backup = backups / ("codex-" + stamp + ".toml")
    # Backup exact bytes, including encoding and comments, before any settings change.
    if target.exists():
        shutil.copy2(target, backup)
    else:
        backup.write_bytes(b"")
    receipt_path = data_dir() / "codex-undo.json"
    old_receipt = None
    if receipt_path.exists():
        old_receipt = json.loads(receipt_path.read_text())
        if old_receipt.get("path") != str(target.resolve()):
            raise ValueError("CW-SETUP-UNDO: CADWiz is already connected to a different copy of Codex. Press Undo connection, then connect again.")
    receipt = {"path": str(target.resolve()), "backup": str(backup),
               "previous": old_receipt["previous"] if old_receipt else previous,
               "installed": desired, "before_hash": hashlib.sha256(before.encode()).hexdigest()}
    # A failed receipt write must not leave settings changed without an undo.
    atomic_write(receipt_path, json.dumps(receipt, indent=2))
    try:
        if (target.read_text(encoding="utf-8-sig") if target.exists() else "") != before:
            raise ValueError("CW-SETUP-CHANGED: Codex changed its settings at the same moment. Nothing was lost. Press Connect again.")
        atomic_write(target, after)
    except Exception:
        if old_receipt:
            atomic_write(receipt_path, json.dumps(old_receipt))
        else:
            receipt_path.unlink(missing_ok=True)
        raise
    return target


def codex_has(info: dict) -> bool:
    """Whether Codex's settings already hold exactly this CADWiz."""
    path = config_path()
    saved = tomllib.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    return saved.get("mcp_servers", {}).get("cadwiz") == server_values(info)


def disconnect() -> None:
    receipt_path = data_dir() / "codex-undo.json"
    receipt = json.loads(receipt_path.read_text())
    target = Path(receipt["path"])
    text = target.read_text(encoding="utf-8-sig")
    if tomllib.loads(text).get("mcp_servers", {}).get("cadwiz") != receipt["installed"]:
        raise ValueError("CW-SETUP-CONFLICT: The CADWiz entry in Codex was changed after CADWiz added it, so Undo left it alone. To remove it, open Settings, MCP servers in Codex.")
    other, _ = _blocks(text)
    updated = other.rstrip() + "\n" + receipt["previous"]
    tomllib.loads(updated)
    backup = data_dir() / "backups" / ("before-disconnect-" + str(time.time_ns()) + ".toml")
    shutil.copy2(target, backup)
    atomic_write(target, updated)
    receipt_path.unlink()


def check(info: dict) -> dict:
    """Local and read-only: silence is never proof that settings are broken."""
    started = time.monotonic()
    status = {"version": VERSION, "code": "CW-SETUP-READY", "message": "Ready to connect your desktop assistant."}
    try:
        if tuple(map(int, info["freecad_version"].split(".")[:2])) < (1, 1):
            raise ValueError("CW-SETUP-FREECAD: FreeCAD 1.1 or newer is required. Get it from freecad.org.")
        path = config_path()
        parsed = tomllib.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
        existing = parsed.get("mcp_servers", {}).get("cadwiz")
        expected_info = dict(info)
        if existing and existing.get('env', {}).get('CADWIZ_CLIENT_APP') == 'codex_cli' and 'client_app' not in info:
            expected_info['client_app'] = 'codex_cli'
        if existing and existing != server_values(expected_info):
            status.update(code="CW-SETUP-PATH", message="The saved OpenAI connection needs an update. Open Connect your AI and press Connect the Codex app.")
    except (OSError, ValueError, KeyError) as error:
        status.update(code="CW-SETUP-CHECK", message=plain(error)[0])
    status["elapsed_ms"] = round((time.monotonic() - started) * 1000, 2)
    return status


def repair_owned(info: dict, pause=time.sleep) -> dict:
    """Repair only an entry this setup previously owned, after two observations.

    A missing heartbeat never triggers a write. A changed third-party entry is
    left alone. Two unsuccessful repairs stop; the UI offers help instead.
    """
    receipt_path = data_dir() / "codex-undo.json"
    if not receipt_path.is_file():
        return check(info)
    for _attempt in range(2):
        receipt = json.loads(receipt_path.read_text())
        target = Path(receipt["path"])
        text = target.read_text(encoding="utf-8-sig") if target.exists() else ""
        current = tomllib.loads(text).get("mcp_servers", {}).get("cadwiz")
        previous = current or receipt.get('installed', {})
        if 'client_app' not in info and previous.get('env', {}).get('CADWIZ_CLIENT_APP') == 'codex_cli':
            info = dict(info, client_app='codex_cli')
        desired = server_values(info)
        if current == desired:
            return check(info)
        if current not in (None, receipt["installed"]):
            return {"code": "CW-SETUP-CONFLICT", "message": "The CADWiz entry in Codex was changed by something else, so CADWiz left it alone. Press Connect to set it up again."}
        pause(0.15)
        if (target.read_text(encoding="utf-8-sig") if target.exists() else "") != text:
            continue
        connect(info, target)
        return {"code": "CW-SETUP-RESTART", "message": "CADWiz repaired its saved connection. To finish, open Connect your AI and press Connect the Codex app."}
    return {"code": "CW-SETUP-STOPPED", "message": "Settings are still changing. Automatic repair stopped. Use Connect or Get help."}


def relocate_duplicates(mod: Path, active: Path) -> list[dict]:
    """Move only positively identified old CADWiz add-ons outside Mod, never delete."""
    import xml.etree.ElementTree as ET
    moved = []
    active = active.resolve()
    for candidate in mod.iterdir() if mod.is_dir() else []:
        resolved = candidate.resolve()
        if candidate.is_symlink() or not candidate.is_dir() or resolved == active or resolved in active.parents:
            continue
        metadata = candidate / "package.xml"
        if not metadata.is_file():
            continue
        try:
            package = ET.parse(metadata).getroot()
            name = next((node.text for node in package if node.tag.rsplit("}", 1)[-1] == "name"), "")
            if name != "CADWiz":
                continue
            destination = data_dir() / "backups" / (candidate.name + "-duplicate-" + str(time.time_ns()))
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(candidate), destination)
            moved.append({"original": str(candidate), "backup": str(destination)})
        except (OSError, ET.ParseError):
            continue
    if moved:
        receipt = data_dir() / "duplicate-undo.json"
        previous = json.loads(receipt.read_text()) if receipt.exists() else []
        atomic_write(receipt, json.dumps(previous + moved, indent=2))
    return moved


def undo_duplicates() -> None:
    receipt = data_dir() / "duplicate-undo.json"
    entries = json.loads(receipt.read_text())
    if any(Path(item["original"]).exists() for item in entries):
        raise ValueError("CW-SETUP-CONFLICT: A newer CADWiz is already in that folder, so the old copy was not put back. Your saved copy is safe.")
    for item in entries:
        shutil.move(item["backup"], item["original"])
    receipt.unlink()


def claude_config_paths() -> list[Path]:
    if sys.platform == "darwin":
        return [Path.home() / "Library/Application Support/Claude/claude_desktop_config.json"]
    if sys.platform.startswith("linux"):
        xdg = os.environ.get("XDG_CONFIG_HOME", "")
        base = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".config"
        return [base / "Claude/claude_desktop_config.json"]
    roaming = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
    local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    paths = [roaming / "Claude/claude_desktop_config.json"]
    for pattern in ("Claude_*", "AnthropicPBC.Claude*"):
        paths += list((local / "Packages").glob(pattern + "/LocalCache/Roaming/Claude/claude_desktop_config.json"))
    return list(dict.fromkeys(paths))


class NameTaken(ValueError):
    """Claude has an entry called cadwiz that CADWiz did not write. The user decides."""


def is_our_claude_entry(entry: object) -> bool:
    """Whether an old CADWiz wrote this entry. Each argument is read as written: str() of
    the list doubles every Windows backslash, and no Windows path was ever recognised."""
    args = entry.get("args") if isinstance(entry, dict) else None
    if not isinstance(args, list):
        return False
    return any(str(arg).replace("\\", "/").rstrip("/").lower().endswith(
        ("integrations/cadwiz_plugin/server.py", "integrations/cadwiz_plugin/offline_launcher.py")) for arg in args)


def old_claude_entry() -> str:
    """What Claude's settings already hold under our name: "" nothing, "ours" or "other"."""
    kinds = set()
    for path in claude_config_paths():
        try:
            entry = json.loads(path.read_text(encoding="utf-8-sig")).get("mcpServers", {}).get("cadwiz")
        except (OSError, ValueError, AttributeError):
            continue            # migrate_legacy_claude reports it
        if entry is not None:
            kinds.add("ours" if is_our_claude_entry(entry) else "other")
    return "other" if "other" in kinds else "ours" if kinds else ""


def migrate_legacy_claude(paths: list[Path] | None = None, *, replace: bool = False) -> list[dict]:
    """Explicit Add-to-Claude action only; retire a positively identified legacy server,
    or, after the user chose Replace, whatever else is called cadwiz. Backed up either way."""
    plans = []
    for path in paths if paths is not None else claude_config_paths():
        if not path.is_file():
            continue
        if path.is_symlink():
            raise ValueError("CW-SETUP-LINK: Claude's settings file is a link to another file, so CADWiz left it alone. In Claude, open Settings, Developer, and remove the old CADWiz entry.")
        text = path.read_text(encoding="utf-8-sig")
        data = json.loads(text)
        previous = data.get("mcpServers", {}).get("cadwiz")
        if previous is None:
            continue
        if not replace and not is_our_claude_entry(previous):
            raise NameTaken("CW-SETUP-CONFLICT: Claude already has something else named CADWiz. Nothing was changed.")
        backup = data_dir() / "backups" / ("claude-" + str(time.time_ns()) + ".json")
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup)
        del data["mcpServers"]["cadwiz"]
        plans.append({"path": str(path), "previous": previous, "backup": str(backup), "before": text, "after": json.dumps(data, indent=2)})
    if not plans:
        return []
    receipt = data_dir() / "claude-undo.json"
    if receipt.exists():
        raise ValueError("CW-SETUP-UNDO: CADWiz already saved one old Claude connection. Press Undo connection first, then Add to Claude again.")
    atomic_write(receipt, json.dumps(plans, indent=2))
    completed = []
    try:
        for item in plans:
            path = Path(item["path"])
            if path.read_text(encoding="utf-8-sig") != item["before"]:
                raise ValueError("CW-SETUP-CHANGED: Claude changed its settings at the same moment. Nothing was lost. Quit Claude completely, then press Add to Claude again.")
            atomic_write(path, item["after"])
            completed.append(item)
    except Exception:
        for item in completed:
            atomic_write(Path(item["path"]), item["before"])
        receipt.unlink(missing_ok=True)
        raise
    return plans


def undo_claude() -> None:
    receipt = data_dir() / "claude-undo.json"
    plans = json.loads(receipt.read_text())
    ready = []
    for item in plans:
        path = Path(item["path"])
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if "cadwiz" in data.get("mcpServers", {}):
            raise ValueError("CW-SETUP-CONFLICT: Claude already has a CADWiz connection, so the old one was not put back. Your backup is safe.")
        data.setdefault("mcpServers", {})["cadwiz"] = item["previous"]
        ready.append((path, json.dumps(data, indent=2)))
    for path, text in ready:
        backup = data_dir() / "backups" / ("before-claude-undo-" + str(time.time_ns()) + ".json")
        shutil.copy2(path, backup)
        atomic_write(path, text)
    receipt.unlink()
