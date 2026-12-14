"""QA-only: native qualification must consume the frozen browser-tested ZIP."""
import hashlib
import json
import shutil
import os
from pathlib import Path
import urllib.request
import zipfile

assert os.environ.get('CI') == 'true'
folder = Path(os.environ['RUNNER_TEMP']) / 'distribution'
folder.mkdir(exist_ok=True)
path = folder / 'cadwiz-1.1.3.zip'
assert not path.exists()
local = os.environ.get('BROWSER_DOWNLOADED_ZIP')
if local:
    original = Path(local).resolve()
    assert original.is_relative_to((Path.home() / 'Downloads').resolve())
    shutil.copyfile(original, path)
else:
    url = os.environ['CANDIDATE_ZIP_URL']
    assert url.startswith('https://release-assets.githubusercontent.com/')
    with urllib.request.urlopen(url, timeout=120) as response, path.open('wb') as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
assert digest == '592f3352a261fc92a2c6bb8c31d69795340333dd4853cd2b71f3fae84998355b'
with zipfile.ZipFile(path) as package:
    assert package.testzip() is None
    assert package.comment.decode() == 'ec72112dcdc2703c29ec76693e0393518ce12c2f'
    assert all(n.startswith('cadwiz-1.1.3/') and '..' not in Path(n).parts for n in package.namelist())
record = {'sha256': digest, 'bytes': path.stat().st_size,
          'source_commit': 'ec72112dcdc2703c29ec76693e0393518ce12c2f',
          'route': 'private GitHub draft asset', 'exact_frozen_archive': True}
Path('frozen-candidate-input.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
