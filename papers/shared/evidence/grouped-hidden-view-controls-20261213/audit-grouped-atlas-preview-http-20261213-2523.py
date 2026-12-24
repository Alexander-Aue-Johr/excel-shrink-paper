"""Check actual loopback responses and decode retained images, without browser claims."""
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import time
from urllib.parse import quote
from urllib.request import urlopen

from PIL import Image
import psutil

from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
URL = 'http://127.0.0.1:24971/'


def main():
    stage_path = BASE / 'grouped-atlas-preview-stage-20261213-2514.json'
    stage = json.loads(stage_path.read_bytes())
    root = Path(stage['root'])
    integration_path = BASE / 'grouped-atlas-preview-integration-20261213-2522.json'
    integration = json.loads(integration_path.read_bytes())
    assert digest(root / 'index.html') == integration['index_sha256']
    assert digest(root / 'atlas-data/catalog.json.gz') == integration['catalog_sha256']
    with gzip.open(root / 'atlas-data/catalog.json.gz', 'rt', encoding='utf-8') as stream:
        catalog = json.load(stream)
    paths = {'index.html', 'atlas-data/catalog.json.gz', 'preview-scope.json',
             *stage['copied_files'], *('atlas-assets/' + name for name in integration['ui_assets'])}
    for book in catalog['books']:
        for observation in book['observations']:
            paths.update((observation['detail'], observation['page']))
    fetched, decoded = {}, {}
    for relative in sorted(paths):
        path = (root / relative).resolve()
        assert path.is_relative_to(root.resolve()) and path.is_file()
        with urlopen(URL + quote(relative, safe='/'), timeout=10) as response:
            assert response.status == 200
            data = response.read()
        actual = hashlib.sha256(data).hexdigest()
        assert actual == digest(path)
        fetched[relative] = actual
        if path.suffix.lower() in ('.png', '.webp', '.jpg', '.jpeg'):
            with Image.open(BytesIO(data)) as image:
                assert 0 < image.width * image.height <= 16_000_000
                image.load()
                decoded[relative] = dict(width=image.width, height=image.height,
                                         rgba_sha256=hashlib.sha256(image.convert('RGBA').tobytes()).hexdigest())
    listeners = [connection for connection in psutil.net_connections(kind='tcp')
                 if connection.status == 'LISTEN' and connection.laddr.ip == '127.0.0.1'
                 and connection.laddr.port == 24971]
    assert len(listeners) == 1
    process = psutil.Process(listeners[0].pid)
    assert str(root).lower() in ' '.join(process.cmdline()).lower()
    proof = dict(at=time.time(), url=URL, root=str(root), server_pid=process.pid,
                 server_birth=process.create_time(), server_mode='read_only_loopback_python_http_server',
                 fetched_files=fetched, decoded_images=decoded,
                 stage_sha256=digest(stage_path), integration_sha256=digest(integration_path),
                 browser_click_verified=False,
                 scope='Four-workbook diagnostic preview. Actual HTTP bytes/image decoding only, not a browser interaction or full Atlas update.')
    (BASE / 'grouped-atlas-preview-http-20261213-2523.json').write_text(
        json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({'http_files_verified': len(fetched), 'images_decoded': len(decoded),
                      'server_pid': process.pid, 'url': URL}))


if __name__ == '__main__':
    main()
