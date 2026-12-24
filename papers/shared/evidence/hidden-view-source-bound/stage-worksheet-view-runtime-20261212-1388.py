"""Stage an explicitly unadmitted view runtime after its isolated build closes."""
import hashlib
import json
from pathlib import Path
import shutil
import time

import native_method_v147 as baseline

BASE = Path(__file__).parent
ROOT = Path('F:/deltasieve-work/post-icde2027/worksheet-view-policy-20261212-1383')
BUILD = Path('I:/deltasieve-work/post-icde2027/isolated-runtime148-build-20261212-1384')
OUT = BASE / 'worksheet-view-runtime-candidate-20261212-1388.json'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not OUT.exists()
    runtime = ROOT / 'runtime-release'
    assert not runtime.exists()
    receipts = {}
    for label in ['host-evidence-tests', 'worksheet-view-tests', 'runtime-build']:
        path = BUILD / (label + '-receipt.json')
        receipt = json.loads(path.read_bytes())
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
        receipts[label] = digest(path)
    admission = baseline.verify_admission()
    assert admission['runtime_asset_revision'] == 147
    parent_path = Path(admission['stage_manifest'])
    parent = json.loads(parent_path.read_bytes())
    manifest_path = ROOT / 'source-manifest.json'
    manifest = json.loads(manifest_path.read_bytes())
    assert len(manifest) == 665
    assert all(digest(ROOT / 'source' / name) == sha for name, sha in manifest.items())
    replacements = {
        'deltasieve.exe': Path('F:/deltasieve-work/post-icde2027/isolated-runtime148-build-cache-20261212-1384/release/deltasieve.exe'),
        'office-capture/run-targeted-comparison.ps1': ROOT / 'source/excel-shrink-cli/office-capture/run-targeted-comparison.ps1',
    }
    for name, identity in parent['files'].items():
        source = Path(parent['runtime']) / name
        assert digest(source) == identity
    runtime.mkdir()
    for name in parent['files']:
        source = replacements.get(name, Path(parent['runtime']) / name)
        destination = runtime / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        assert digest(destination) == digest(source)
    files = {name: digest(runtime / name) for name in parent['files']}
    changed = sorted(name for name in files if files[name] != parent['files'][name])
    assert changed == sorted(replacements)
    result = {'at': time.time(), 'status': 'private_candidate_pending_native_qualification',
              'method': 'explicit-hidden-worksheet-view-v1', 'source': str(ROOT / 'source'),
              'runtime': str(runtime), 'source_manifest': str(manifest_path),
              'source_manifest_sha256': digest(manifest_path), 'files': files,
              'binary_sha256': files['deltasieve.exe'], 'changed_runtime_assets': changed,
              'parent_stage_sha256': digest(parent_path),
              'parent_admission_sha256': digest(baseline.ADMISSION), 'build_receipts': receipts,
              'scope': 'Not admitted. Native controls, source-bound observation gates and report presentation remain pending. No corpus credit.'}
    with OUT.open('x') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({'status': result['status'], 'assets': len(files), 'changed': changed}))


if __name__ == '__main__':
    main()
