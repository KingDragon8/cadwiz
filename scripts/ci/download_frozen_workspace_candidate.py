"""QA-only: native qualification must consume the frozen browser-tested ZIP."""
import hashlib
import json
import os
from pathlib import Path
import urllib.request
import zipfile

assert os.environ.get('CI') == 'true'
folder = Path(os.environ['RUNNER_TEMP']) / 'distribution'
folder.mkdir(exist_ok=True)
path = folder / 'cadwiz-1.1.3.zip'
assert not path.exists()
url = os.environ['CANDIDATE_ZIP_URL']
assert url.startswith('https://release-assets.githubusercontent.com/')
with urllib.request.urlopen(url, timeout=120) as response, path.open('wb') as output:
    while chunk := response.read(1024 * 1024):
        output.write(chunk)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
assert digest == 'c83d6efe7603f4323023da7d49825f773d27a959a4bbf8904c210cb38a4262df'
with zipfile.ZipFile(path) as package:
    assert package.testzip() is None
    assert package.comment.decode() == '478146523779d95ed313e21877d6c305dd917631'
    assert all(n.startswith('cadwiz-1.1.3/') and '..' not in Path(n).parts for n in package.namelist())
record = {'sha256': digest, 'bytes': path.stat().st_size,
          'source_commit': '478146523779d95ed313e21877d6c305dd917631',
          'route': 'private GitHub draft asset', 'exact_frozen_archive': True}
Path('frozen-candidate-input.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
