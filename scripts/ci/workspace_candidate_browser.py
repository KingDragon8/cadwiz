"""Download exact private candidate bytes with native browser security enabled.

QA harness only; never part of the frozen product candidate. No credential or
temporary signed URL is written into evidence.
"""
import hashlib
import http.server
import json
import os
from pathlib import Path
import platform
import subprocess
import threading
import time
import urllib.error
import urllib.request

from selenium import webdriver

assert os.environ.get('CI') == 'true', 'Disposable CI browser profile only'
browser = os.environ['QA_BROWSER']
filename = 'cadwiz-1.1.3.zip'
expected = 'c83d6efe7603f4323023da7d49825f773d27a959a4bbf8904c210cb38a4262df'
out = Path('browser-evidence'); out.mkdir(exist_ok=True)
download_dir = Path.home() / 'Downloads'; download_dir.mkdir(exist_ok=True)
target = download_dir / filename
assert not target.exists(), 'Never overwrite an existing download'
report = {'browser': browser, 'os': platform.platform(), 'architecture': platform.machine(),
          'source_commit': '478146523779d95ed313e21877d6c305dd917631',
          'expected_sha256': expected, 'route': 'authenticated private GitHub candidate asset',
          'status': 'FAIL', 'security_controls_disabled': False}
driver = None
server = None
stop = threading.Event()


def safari_permission_watch():
    # A Downloads-folder consent is an OS sheet, not a WebDriver JS alert.
    script = '''tell application "System Events"
      tell process "Safari"
        if (count of windows) > 0 then
          if exists sheet 1 of front window then
            set dialogText to (value of static texts of sheet 1 of front window) as text
            if dialogText contains "Downloads" then
              if exists button "Allow" of sheet 1 of front window then
                click button "Allow" of sheet 1 of front window
                return "downloads-consent-accepted"
              end if
            end if
          end if
        end if
      end tell
    end tell'''
    while not stop.wait(1):
        proc = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=12)
        if proc.stdout.strip() == 'downloads-consent-accepted':
            report['downloads_folder_consent_accepted'] = True


try:
    meta = json.loads(subprocess.check_output(['gh', 'release', 'view', 'candidate-1.1.3-4781465',
        '--repo', 'KingDragon8/cadwiz', '--json', 'isDraft,assets']))
    assert meta['isDraft'], 'Certification must not publish the candidate'
    asset = next(a for a in meta['assets'] if a['name'] == filename)
    assert asset['digest'] == 'sha256:' + expected

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    request = urllib.request.Request(asset['apiUrl'], headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Accept': 'application/octet-stream', 'X-GitHub-Api-Version': '2022-11-28'})
    try:
        urllib.request.build_opener(NoRedirect).open(request, timeout=30)
        raise AssertionError('Expected private asset redirect')
    except urllib.error.HTTPError as exc:
        assert exc.code in (301, 302, 307)
        signed_url = exc.headers['Location']

    class Link(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == '/download':
                self.send_response(302); self.send_header('Location', signed_url); self.end_headers()
            else:
                self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers()
                self.wfile.write(b'<a id="download" href="/download">Download private CADWiz test candidate</a>')

    server = http.server.HTTPServer(('127.0.0.1', 0), Link)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if browser == 'chrome':
        options = webdriver.ChromeOptions()
        options.add_experimental_option('excludeSwitches', [
            'disable-background-networking', 'disable-client-side-phishing-detection',
            'safebrowsing-disable-auto-update'])
        options.add_experimental_option('prefs', {'download.default_directory': str(download_dir),
                                                 'safebrowsing.enabled': True})
        driver = webdriver.Chrome(options=options)
        report['safe_browsing_requested'] = True
    elif browser == 'firefox':
        options = webdriver.FirefoxOptions()
        for pref in ['browser.safebrowsing.downloads.enabled', 'browser.safebrowsing.malware.enabled',
                     'browser.safebrowsing.phishing.enabled']:
            options.set_preference(pref, True)
        driver = webdriver.Firefox(options=options)
        report['safe_browsing_requested'] = True
    elif browser == 'safari':
        driver = webdriver.Safari()
        threading.Thread(target=safari_permission_watch, daemon=True).start()
    else:
        raise ValueError('Unsupported browser')
    report['browser_version'] = driver.capabilities['browserVersion']
    driver.set_page_load_timeout(30)
    driver.get('http://127.0.0.1:' + str(server.server_port))
    driver.save_screenshot(str(out / 'before-download.png'))
    try:
        driver.find_element('id', 'download').click()
    except Exception as exc:
        report['navigation_event'] = type(exc).__name__
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline:
        if target.is_file() and target.stat().st_size == asset['size']:
            break
        time.sleep(1)
    report['observed_download_names'] = [p.name for p in download_dir.iterdir()
                                        if p.name.startswith('cadwiz') or p.suffix == '.download']
    assert target.is_file(), 'Native browser did not save the candidate'
    report['downloaded_bytes'] = target.stat().st_size
    report['sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
    assert report['sha256'] == expected
    if platform.system() == 'Darwin':
        proc = subprocess.run(['xattr', '-p', 'com.apple.quarantine', str(target)], capture_output=True, text=True)
        report['quarantine_attribute_present'] = proc.returncode == 0
        report['quarantine_attribute'] = proc.stdout.strip()
    report['status'] = 'PASS'
except Exception as exc:
    report['error_type'] = type(exc).__name__
finally:
    stop.set()
    (out / 'browser-result.json').write_text(json.dumps(report, indent=2))
    if driver:
        driver.quit()
    if server:
        server.shutdown()
raise SystemExit(0 if report['status'] == 'PASS' else 1)
