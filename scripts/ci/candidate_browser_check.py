"""Test the private GitHub release asset using the real browser and its normal security settings."""
import http.server
import threading
import subprocess
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import zipfile

from selenium import webdriver

expected = "4caf95c182c463cea1da2571d5862f1bfc569ec1f6a782cc96ce5c7db35301cf"
browser = os.environ["QA_BROWSER"]
downloads = Path.home() / "Downloads"
downloads.mkdir(exist_ok=True)
target = downloads / "cadwiz-1.1.2.zip"
assert not target.exists()
result = {"browser": browser, "os": platform.platform(), "architecture": platform.machine(),
          "route": "private GitHub release asset", "passed": False}
driver = None
try:
    driver = {"safari": webdriver.Safari, "firefox": webdriver.Firefox, "chrome": webdriver.Chrome}[browser]()
    result["browser_version"] = driver.capabilities["browserVersion"]
    driver.set_page_load_timeout(25)
    if browser == "safari":
        # Check transport separately from the Safari download-folder permission dialog.
        from urllib.parse import urlsplit
        endpoint = os.environ["CANDIDATE_URL"]
        base = urlsplit(endpoint)
        driver.get(f"{base.scheme}://{base.netloc}/")
        driver.set_script_timeout(90)
        answer = driver.execute_async_script("""
            const [url, done] = arguments;
            fetch(url).then(async response => {
              const bytes = await response.arrayBuffer();
              const hash = await crypto.subtle.digest('SHA-256', bytes);
              done({status:response.status, size:bytes.byteLength,
                    sha256:Array.from(new Uint8Array(hash), x=>x.toString(16).padStart(2,'0')).join('')});
            }).catch(e => done({error:e.name}));
        """, endpoint)
        result["safari_network_result"] = answer
    class Link(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            if self.path == "/download":
                self.send_response(302)
                self.send_header("Location", os.environ["CANDIDATE_URL"])
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type","text/html")
            self.end_headers()
            self.wfile.write(b'<a id="asset" href="/download">Download CADWiz for macOS</a>')
    server = http.server.HTTPServer(("127.0.0.1",0),Link)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    driver.get(f"http://127.0.0.1:{server.server_port}/")
    try:
        driver.find_element("id","asset").click()
    except Exception as exc:
        result["navigation_event"] = type(exc).__name__
    for sec in range(90):
        if target.is_file() and target.stat().st_size == 52479812:
            break
        if sec in (2,12,30):
            try:
                alert=driver.switch_to.alert
                if "download" in alert.text.lower():
                    alert.accept()
                    result["download_prompt_accepted"]=True
            except Exception:
                pass
        time.sleep(1)
    result["observed_download_entries"]=[p.name for p in downloads.iterdir() if p.name.startswith("cadwiz") or p.suffix in (".download",".zip")]
    if not target.exists() and result.get("safari_network_result", {}).get("sha256") == expected:
        result["transport_verified"] = True
    assert target.is_file()
    result["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
    assert result["sha256"] == expected
    with zipfile.ZipFile(target) as package:
        assert package.testzip() is None
        manifest = json.loads(package.read("cadwiz-1.1.2/CADWiz/Resources/claude-extension/manifest.json"))
        assert manifest["version"] == "1.1.2"
    result["passed"] = True
except Exception as exc:
    result["error_type"] = type(exc).__name__
finally:
    Path("browser-result.json").write_text(json.dumps(result, indent=2))
    if driver:
        driver.quit()
raise SystemExit(0 if result["passed"] else 1)
