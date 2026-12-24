"""Derive a separate small preview using only the isolated presentation build."""
import gzip
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import time

from bounded_health_read_v1 import read_health
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
SOURCE = Path('D:/deltasieve-work/post-icde2027/atlas-view-presentation-20261212-1425')
BUILD = Path('I:/deltasieve-work/post-icde2027/atlas-view-presentation-build-20261212-1426')
ROOT = Path('I:/deltasieve-work/post-icde2027/atlas-observation-context-preview-20261212-1427')
JOB = Path('I:/deltasieve-work/post-icde2027/atlas-observation-preview-derive-job-20261212-1434')


def main():
    for label in ['atlas-tests', 'runtime-build']:
        receipt = json.loads((BUILD / (label + '-receipt.json')).read_bytes())
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    manifest = json.loads((SOURCE / 'source-manifest.json').read_bytes())
    assert len(manifest) == 665
    assert all(digest(SOURCE / 'source' / name) == sha for name, sha in manifest.items())
    binary = Path('D:/deltasieve-work/post-icde2027/isolated-atlas-view-presentation-build-cache-20261212-1426/release/deltasieve.exe')
    runtime = SOURCE / 'runtime-presentation'
    runtime.mkdir(exist_ok=True)
    if not (runtime / binary.name).exists():
        shutil.copyfile(binary, runtime / binary.name)
    assert digest(binary) == digest(runtime / binary.name)
    specification = importlib.util.spec_from_file_location('bounded_preview', BASE / 'bounded-file-experiment-1315-20261203.py')
    bounded = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(bounded)
    bounded.ROOT = JOB
    bounded.native.RESERVES = [(drive, 8 if drive in ['C', 'G'] else 4)
                               for drive in ['C', 'G', 'I', 'E', 'F', 'D', 'J', 'V', 'R']]
    prior_check = bounded.native.require_resources

    def healthy():
        prior_check()
        health = read_health(Path('I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json'))
        assert time.time() - health['timestamp'] < 20
        assert not health['action'] and not health['wsl_pids']

    bounded.native.require_resources = healthy
    JOB.mkdir()
    (JOB / 'temp').mkdir()
    os.environ['RAYON_NUM_THREADS'] = '2'
    bounded.run([str(runtime / binary.name), 'atlas', str(ROOT)], 'preview-derive', timeout_seconds=300)
    with gzip.open(ROOT / 'atlas-data/catalog.json.gz', 'rt', encoding='utf-8') as stream:
        catalog = json.load(stream)
    observations = [observation for book in catalog['books'] for observation in book['observations']]
    assert len(catalog['books']) == 2 and len(observations) == 3
    assert all(observation['observation_view']['policy'] == 'explicit-hidden-worksheet-view-v1'
               for observation in observations)
    provenance = json.loads((ROOT / 'source-provenance.json').read_bytes())
    for row in provenance['observations']:
        assert digest(ROOT / 'pairs' / row['pair_id'] / 'report.json') == row['report_sha256']
    assert 'id="observation-context"' in (ROOT / 'index.html').read_text(encoding='utf-8')
    assert 'observationContextLabel' in (ROOT / 'atlas-assets/model.js').read_text(encoding='utf-8')
    proof = {'at': time.time(), 'status': 'derived_pending_link_http_and_browser_checks',
             'root': str(ROOT), 'books': len(catalog['books']), 'observations': len(observations),
             'binary': str(runtime / binary.name), 'binary_sha256': digest(runtime / binary.name),
             'source_manifest_sha256': digest(SOURCE / 'source-manifest.json'),
             'index_sha256': digest(ROOT / 'index.html'), 'catalog_sha256': digest(ROOT / 'atlas-data/catalog.json.gz'),
             'runtime_purpose': 'offline_atlas_explicit_observation_context_only',
             'browser_click_verified': False, 'scope': 'Small private preview of two synthetic and one real admitted observation. Not current corpus coverage. Old Atlas064 unchanged.'}
    with (BASE / 'atlas-observation-preview-derived-20261212-1434.json').open('x') as stream:
        json.dump(proof, stream, indent=2)
    print('Derived two books and three source-bound observation contexts; audits pending.')


if __name__ == '__main__':
    main()
