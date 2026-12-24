"""Serve only the audited private preview on a separate loopback port."""
import gzip
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

import psutil

from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/atlas-observation-context-preview-20261212-1427')
PORT = 24965


def main():
    derived = json.loads((BASE / 'atlas-observation-preview-derived-20261212-1434.json').read_bytes())
    audit = json.loads((BASE / 'atlas-observation-preview-link-audit-20261212-1435.json').read_bytes())
    assert derived['books'] == 2 and derived['observations'] == 3
    assert audit['status'] == 'local_links_and_three_retained_bundles_verified' and not audit['missing']
    assert digest(ROOT / 'index.html') == derived['index_sha256']
    assert digest(ROOT / 'atlas-data/catalog.json.gz') == derived['catalog_sha256']
    assert (ROOT / '.atlas-browser-audit-pending').is_file()
    manifest = ROOT / 'shared-archives.json'
    presentation = json.loads((ROOT / 'shared-evidence-presentation.json').read_bytes())
    assert presentation['archive_manifest_sha256'] == digest(manifest)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', PORT))
    marker = ROOT / '.atlas-build-pending'
    assert marker.resolve().parent == ROOT.resolve() and marker.is_file() and not marker.is_symlink()
    marker.unlink()
    command = [sys.executable, str(BASE / 'serve_shared_archive_atlas.py'), '--root', str(ROOT),
               '--archives', str(manifest), '--archives-sha256', digest(manifest), '--port', str(PORT)]
    with (ROOT / 'server.stdout.log').open('xb') as stdout, (ROOT / 'server.stderr.log').open('xb') as stderr:
        process = subprocess.Popen(command, cwd=str(BASE), stdout=stdout, stderr=stderr,
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    birth = psutil.Process(process.pid).create_time()
    deadline = time.monotonic() + 20
    while True:
        if process.poll() is not None:
            raise RuntimeError('Preview server exited; inspect the same process logs before retrying')
        try:
            with urlopen(f'http://127.0.0.1:{PORT}/', timeout=2) as response:
                import hashlib
                assert response.status == 200 and hashlib.sha256(response.read()).hexdigest() == derived['index_sha256']
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise RuntimeError('Startup not confirmed; inspect this same server, do not launch a duplicate')
            time.sleep(0.1)
    fetched = []
    with gzip.open(ROOT / 'atlas-data/catalog.json.gz', 'rt', encoding='utf-8') as stream:
        catalog = json.load(stream)
    for book in catalog['books']:
        for observation in book['observations']:
            for key in ['detail', 'page']:
                relative = observation[key]
                with urlopen(f'http://127.0.0.1:{PORT}/{relative}', timeout=5) as response:
                    payload = response.read()
                    assert response.status == 200
                    assert hashlib.sha256(payload).hexdigest() == digest(ROOT / relative)
                fetched.append(relative)
            detail = json.loads(gzip.decompress((ROOT / observation['detail']).read_bytes()))
            for pair in detail['report']['comparisons']:
                for finding in pair.get('findings', []) + pair.get('charts', []):
                    for field in ['left_png', 'right_png', 'left_image', 'right_image']:
                        if not finding.get(field):
                            continue
                        relative = detail['image_base'] + finding[field]
                        with urlopen(f'http://127.0.0.1:{PORT}/{relative}', timeout=5) as response:
                            assert response.status == 200
                            assert hashlib.sha256(response.read()).hexdigest() == digest(ROOT / relative)
                        fetched.append(relative)
    assert psutil.Process(process.pid).create_time() == birth
    proof = {'at': time.time(), 'status': 'serving_private_preview_http_payloads_verified_browser_pending',
             'pid': process.pid, 'birth': birth, 'url': f'http://127.0.0.1:{PORT}/', 'root': str(ROOT),
             'http_payload_count': len(fetched) + 1, 'server_source_sha256': digest(BASE / 'serve_shared_archive_atlas.py'),
             'index_sha256': derived['index_sha256'], 'catalog_sha256': derived['catalog_sha256'],
             'browser_click_verified': False,
             'scope': 'Loopback-only diagnostics preview. Actual browser clicks/layout are unverified. Atlas064 and scientific native sources remain unchanged.'}
    with (BASE / 'atlas-observation-preview-server-20261212-1436.json').open('x') as stream:
        json.dump(proof, stream, indent=2)
    print(json.dumps({key: proof[key] for key in ['status', 'url', 'http_payload_count', 'browser_click_verified']}))


if __name__ == '__main__':
    main()
