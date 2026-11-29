# SPDX-License-Identifier: LGPL-2.1-or-later
"""Isolated installer failure tests. Never installs into the owner profile."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('installer-failure-matrix'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=True)
    xml = output / 'results.xml'
    with (output / 'pytest.log').open('w', encoding='utf8') as log:
        result = subprocess.run([sys.executable, '-m', 'pytest', 'tests/test_windows_installer_repair.py',
            '-o', 'addopts=', '-q', '--junitxml=' + str(xml)], cwd=root, stdout=log, stderr=subprocess.STDOUT)
    cases = list(ET.parse(xml).iter('testcase')) if xml.exists() else []
    failures = [c.get('name') for c in cases if c.find('failure') is not None or c.find('error') is not None]
    skips = [c.get('name') for c in cases if c.find('skipped') is not None]
    passed = result.returncode == 0 and bool(cases) and not failures and not skips
    report = {'passed': passed, 'level': 'isolated filesystem fixtures and injected failures',
              'tests': len(cases), 'failures': failures, 'skipped': skips,
              'cases': [c.get('name') for c in cases],
              'not_tested': ['hard power loss/process termination', 'native OS file locking/ACL policies',
                             'browser downloads and Mark of the Web', 'SmartScreen/Defender/Smart App Control',
                             'low free space on a real volume', 'all historical releases and operating systems']}
    (output / 'summary.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(('PASS' if passed else 'FAIL') + ': ' + str(len(cases)) + ' installer cases; ' + str(output))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
