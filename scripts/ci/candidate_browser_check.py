"""Test the private GitHub release asset using the real browser and its normal security settings."""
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
    try:
        driver.get(os.environ["CANDIDATE_URL"])
    except Exception:
        # A download can cancel page navigation. Only final file evidence counts.
        pass
    for _ in range(120):
        if target.is_file() and target.stat().st_size == 52479812:
            break
        time.sleep(1)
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
