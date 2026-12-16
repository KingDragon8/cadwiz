# SPDX-License-Identifier: LGPL-2.1-or-later
"""Real installed Flathub FreeCAD + host bundled MCP, no extra permissions."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_ID = "org.freecad.FreeCAD"


def wait(predicate, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.2)
    raise TimeoutError("Native Flatpak fixture did not reach expected state")


async def probe(addon, document, *, edit=False, denied=False):
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    launcher = addon / "src/integrations/cadwiz_plugin/offline_launcher.py"
    runtime = json.loads((Path(os.environ["CADWIZ_SETUP_DIR"])/"runtime.json").read_text())
    env = dict(os.environ, CADWIZ_CLIENT_APP="codex_cli", CADWIZ_FLATPAK="1",
               CADWIZ_FLATPAK_INSTALLATION=runtime["installation_id"])
    async with stdio_client(StdioServerParameters(command=sys.executable, args=[str(launcher)], env=env)) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            listed = await client.list_tools()
            assert any(t.name == "inspect_document" for t in listed.tools)
            async def call(name, args):
                result = await client.call_tool(name, args)
                assert not result.isError, result
                return json.loads(next(c.text for c in result.content if c.type == "text"))
            inspection = await call("inspect_document", {"document": document})
            if denied:
                assert not inspection.get("ok"), inspection
                return
            assert inspection.get("ok"), inspection
            if edit:
                authority = await call("document_operation", {"mode":"modify", "document":document})
                assert authority.get("ok"), authority
                changed = await call("edit_object", {"document":document, "parameters":{"Params.Width":"45 mm"}})
                assert changed.get("ok") or changed.get("success"), changed
                saved = await call("save_document", {"document":document})
                assert saved.get("ok"), saved


def main():
    assert os.environ.get("CI") == "true", "Disposable CI only"
    qa = Path.home()/".var/app"/APP_ID/"data/CADWiz-native-qa"
    qa.mkdir(parents=True, exist_ok=False)
    shutil.copytree(ROOT/"CADWiz", qa/"CADWiz")
    shutil.copyfile(ROOT/"scripts/ci/native_fixtures.py", qa/"native_fixtures.py")
    macro = qa/"Native.FCMacro"
    shutil.copyfile(ROOT/"scripts/ci/flatpak_native_gui.FCMacro", macro)
    os.environ["CODEX_HOME"] = str(qa/"host-codex")
    os.environ["CADWIZ_SETUP_DIR"] = str(qa/"host-setup")
    overrides = subprocess.check_output(["flatpak","override","--user","--show",APP_ID], text=True)
    commit = subprocess.check_output(["flatpak","info","--user","--show-commit",APP_ID], text=True).strip()
    processes = []
    def launch(select):
        for name in ("ready.json", "stop", "final.json", "select-initial"):
            (qa/name).unlink(missing_ok=True)
        if select:
            (qa/"select-initial").touch()
        log = (qa/f"freecad-{len(processes)}.log").open("w")
        # Only reduce standard package permissions; no new host/socket grants.
        process = subprocess.Popen(["flatpak","run","--nofilesystem=host","--nofilesystem=home",APP_ID,str(macro)],
                                   stdout=log,stderr=log)
        processes.append((process,log))
        def ready():
            assert process.poll() is None, f"FreeCAD exited {process.poll()}"
            return (qa/"ready.json").exists()
        wait(ready)
        return process, json.loads((qa/"ready.json").read_text())
    def stop(process):
        (qa/"stop").touch()
        wait(lambda: (qa/"final.json").exists())
        process.wait(timeout=30)
        assert process.returncode == 0
    try:
        first, info = launch(True)
        assert info["sandbox_id"] == APP_ID
        sandbox_addon = Path(info["addon"])
        assert sandbox_addon.is_relative_to(qa.parent)
        addon = ROOT / "CADWiz"
        command = [sys.executable,str(addon/"src/integrations/cadwiz_plugin/flatpak_host.py"),"--connect","codex-cli"]
        subprocess.run(command,check=True,timeout=90)
        runtime = json.loads((Path(os.environ["CADWIZ_SETUP_DIR"])/"runtime.json").read_text())
        assert Path(runtime["addon"]) == addon and Path(runtime["sandbox_addon"]) == sandbox_addon
        asyncio.run(asyncio.wait_for(probe(addon,info["document"],edit=True),90))
        stop(first)
        first_final = json.loads((qa/"final.json").read_text())
        assert first_final["valid"] and abs(first_final["width"]-45)<.001, first_final
        second, reopened = launch(False)
        assert reopened["instance_id"] != info["instance_id"]
        asyncio.run(asyncio.wait_for(probe(addon,reopened["document"],denied=True),45))
        (qa/"select").touch()
        wait(lambda: not (qa/"select").exists())
        asyncio.run(asyncio.wait_for(probe(addon,reopened["document"]),45))
        stop(second)
        reopened_final = json.loads((qa/"final.json").read_text())
        assert reopened_final["valid"] and abs(reopened_final["width"]-45)<.001, reopened_final
        assert subprocess.check_output(["flatpak","override","--user","--show",APP_ID],text=True)==overrides
        evidence = {"status":"PASS","flatpak_commit":commit,"freecad_version":info["freecad_version"],
                    "host_mcp_inspection":True,"native_edit_measured_mm":45,"reopen_requires_selection":True,
                    "permissions_unchanged":True,"scope":"native Linux sandbox and host MCP test client, not live Claude or Codex account"}
        (qa/"result.json").write_text(json.dumps(evidence,indent=2))
        print(json.dumps(evidence,indent=2))
    finally:
        (qa/"stop").touch()
        for process,log in processes:
            if process.poll() is None:
                try: process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    process.wait(timeout=15)
            log.close()


if __name__ == "__main__":
    main()
