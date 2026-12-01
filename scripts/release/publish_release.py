"""Canonical GitHub download publisher. Invoke only with owner publication approval.

No GitHub write runs until the complete exact-artifact certificate passes.
Existing branches, tags and releases are never force-updated or overwritten.
Website deployment must use certified_publish.py around its deployment command.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

from verify_release_certificate import validate


def publish(certificate, *, execute=False, stable=False):
    verified=validate(Path(certificate))
    if verified['product'] != 'CADWiz' or not re.fullmatch(r'\d+\.\d+\.\d+',verified['version']):
        raise ValueError('CADWiz release identity required')
    version=verified['version'];tag='v'+version
    folder=Path(certificate).resolve().parent
    artifacts={Path(item['path']).name:folder/item['path'] for item in verified['certified_artifacts']}
    required=[f'cadwiz-{version}.zip',f'CADWiz-Setup-{version}.exe','CADWiz.mcpb']
    if any(name not in artifacts for name in required):
        raise ValueError('Certified ZIP, Windows Setup and MCPB are all required')
    plan={'tag':tag,'source_commit':verified['source_commit'],'artifacts':[str(artifacts[name]) for name in required], 'prerelease':not stable}
    if not execute:
        return plan
    root=Path(__file__).resolve().parents[2]
    commit=verified['source_commit']
    # Confirm this source actually declares the certified version before publishing it.
    import tomllib
    metadata=subprocess.check_output(['git','show',commit+':pyproject.toml'],cwd=root).decode('utf8')
    if tomllib.loads(metadata)['project']['version'] != version:
        raise ValueError('Certified source/version mismatch')
    remote=subprocess.check_output(['git','ls-remote','origin','refs/tags/'+tag,'refs/heads/release/'+version],cwd=root).strip()
    if remote:
        raise ValueError('Release branch or tag already exists; preserve it and choose a new version')
    validate(Path(certificate))  # Recheck exact bytes immediately before writes.
    subprocess.run(['git','push','--atomic','origin',commit+':refs/heads/release/'+version,commit+':refs/tags/'+tag],cwd=root,check=True)
    subprocess.run(['gh','release','create',tag,'--repo','KingDragon8/cadwiz','--verify-tag', *([] if stable else ['--prerelease']),
                    '--title','CADWiz '+version,'--notes','Reliability and usability update. See the bundled release notes.',
                    *plan['artifacts']],cwd=root,check=True)
    # Verify the public delivery bytes after upload; a mismatch is a failed release.
    import hashlib
    import urllib.request
    expected={Path(item['path']).name:item['sha256'] for item in verified['certified_artifacts']}
    for name in required:
        digest=hashlib.sha256()
        url='https://github.com/KingDragon8/cadwiz/releases/download/'+tag+'/'+name
        with urllib.request.urlopen(url,timeout=60) as response:
            for chunk in iter(lambda:response.read(1024*1024),b''):
                digest.update(chunk)
        if digest.hexdigest()!=expected[name]:
            raise ValueError('Published artifact hash mismatch: '+name)
    return plan


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('certificate',type=Path)
    parser.add_argument('--execute',action='store_true',help='Publish only under explicit owner authorization')
    parser.add_argument('--stable',action='store_true',help='Publish the certified candidate as a stable release; default remains prerelease')
    args=parser.parse_args()
    try:
        print(json.dumps(publish(args.certificate,execute=args.execute,stable=args.stable),indent=2))
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as error:
        print('PUBLICATION BLOCKED: '+str(error))
        return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
