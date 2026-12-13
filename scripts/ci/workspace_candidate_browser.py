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
import socketserver
import threading
import time
import urllib.error
import urllib.request

from selenium import webdriver

assert os.environ.get('CI') == 'true', 'Disposable CI browser profile only'
browser = os.environ['QA_BROWSER']
filename = 'cadwiz-1.1.3.zip'
expected = '12d8145c8d4522ac16b1705982d7951d9a6831bdc962e3aa8fcb241450e99d83'
out = Path('browser-evidence'); out.mkdir(exist_ok=True)
download_dir = Path.home() / 'Downloads'; download_dir.mkdir(exist_ok=True)
target = download_dir / filename
assert not target.exists(), 'Never overwrite an existing download'
report = {'browser': browser, 'os': platform.platform(), 'architecture': platform.machine(),
          'source_commit': '1781690ba2e72722d05cd32406f68db7f6fc5f54',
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
    # A read-only GITHUB_TOKEN cannot read a draft release. The owner-side
    # stager supplies only a short-lived asset URL, never an account token.
    signed_url = os.environ['CANDIDATE_URL']
    assert signed_url.startswith('https://release-assets.githubusercontent.com/')
    asset = {'size': 52483517}

    class Link(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == '/download':
                self.send_response(302); self.send_header('Location', signed_url); self.end_headers()
            else:
                self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers()
                self.wfile.write(b'<a id="download" href="/download">Download private CADWiz test candidate</a>')

    class LoopbackHTTPServer(http.server.HTTPServer):
        def server_bind(self):
            # HTTPServer's default reverse DNS lookup is unnecessary for this
            # local redirect fixture. Never discover the runner's LAN identity.
            socketserver.TCPServer.server_bind(self)
            self.server_name = '127.0.0.1'
            self.server_port = self.server_address[1]

    server = LoopbackHTTPServer(('127.0.0.1', 0), Link)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if browser == 'chrome':
        options = webdriver.ChromeOptions()
        options.ignore_local_proxy_environment_variables()
        options.add_experimental_option('excludeSwitches', [
            'disable-background-networking', 'disable-client-side-phishing-detection',
            'safebrowsing-disable-auto-update'])
        options.add_experimental_option('prefs', {'download.default_directory': str(download_dir),
                                                 'safebrowsing.enabled': True})
        driver = webdriver.Chrome(options=options)
        report['safe_browsing_requested'] = True
    elif browser == 'firefox':
        options = webdriver.FirefoxOptions()
        options.ignore_local_proxy_environment_variables()
        for pref in ['browser.safebrowsing.downloads.enabled', 'browser.safebrowsing.malware.enabled',
                     'browser.safebrowsing.phishing.enabled']:
            options.set_preference(pref, True)
        driver = webdriver.Firefox(options=options)
        report['safe_browsing_requested'] = True
    elif browser == 'safari':
        options = webdriver.SafariOptions()
        options.ignore_local_proxy_environment_variables()
        driver = webdriver.Safari(options=options)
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
