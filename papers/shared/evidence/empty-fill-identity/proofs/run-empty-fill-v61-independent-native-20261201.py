"""Observe explicit native areas independently of the empty-fill selector qualification."""
import hashlib
import importlib.util
import json
import os
import time
from pathlib import Path

from PIL import Image

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
ROOT = WORK / 'empty-fill-v61-independent-native-20261201'
INPUTS = WORK / 'empty-fill-v60-native-fixture-inputs-20261201'
MANIFEST = BASE / 'runtime-empty-fill-identity-v61-20261201.json'
manifest = json.loads(MANIFEST.read_text())
assert manifest['admission_status'] == 'isolated_empty_fill_identity_native_qualification_pending'
runtime = Path(manifest['runtime'])


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


assert digest(runtime / 'deltasieve.exe') == manifest['binary_sha256']
assert not ROOT.exists()
ROOT.mkdir()
(ROOT / 'temp').mkdir()
spec = importlib.util.spec_from_file_location('bounded', BASE / 'run-pfas-resave-before-shrink-20261201.py')
bounded = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bounded)
bounded.ROOT = ROOT
os.environ.update(
    EXCEL_SHRINK_CAPTURE_DIR=str(runtime / 'office-capture'),
    EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(ROOT / 'profiles'),
    EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='2',
    EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',
)
inputs = json.loads((INPUTS / 'inputs.json').read_text())
for fixture in inputs['fixtures']:
    assert digest(Path(fixture['path'])) == fixture['sha256']
records = []
for name, expected_difference in [('normalized', False), ('paint-negative', True)]:
    output = ROOT / name
    command = [
        'powershell.exe', '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass',
        '-File', str(runtime / 'office-capture/run-targeted-comparison.ps1'),
        '-Binary', str(runtime / 'deltasieve.exe'),
        '-Original', str(INPUTS / 'original.xlsx'), '-Default', str(INPUTS / (name + '.xlsx')),
        '-Output', str(output), '-ObservatoryGroup', str(ROOT / 'observatory'),
        '-ReferencePlan', str(INPUTS / 'reference-plan.json'),
        '-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600',
    ]
    bounded.run_bounded(command, ROOT / (name + '.log'), timeout=600)
    reference_path = output / 'reference.json'
    reference = json.loads(reference_path.read_text())
    assert reference['status'] == 'completed'
    assert reference['selection'] == 'explicit_independent_reference_plan'
    assert len(reference['regions']) == 1
    region = reference['regions'][0]
    assert region['pixels_compared'] and not region['geometry_differs']
    images = []
    for image in region['images']:
        path = output / image['file']
        assert digest(path) == image['sha256'] and path.stat().st_size == image['bytes']
        with Image.open(path) as decoded:
            images.append((decoded.size, decoded.convert('RGBA').tobytes()))
    assert images[0][0] == images[1][0]
    assert (images[0][1] != images[1][1]) == region['pixels_differ'] == expected_difference
    records.append({'name': name, 'reference': str(reference_path),
                    'reference_sha256': digest(reference_path),
                    'expected_and_observed_difference': expected_difference,
                    'receipt_sha256': digest(ROOT / (name + '.receipt.json'))})
for fixture in inputs['fixtures']:
    assert digest(Path(fixture['path'])) == fixture['sha256']
proof = {'status': 'explicit_native_empty_fill_positive_and_red_fill_negative_verified',
         'verified': time.time(), 'manifest_sha256': digest(MANIFEST),
         'binary_sha256': manifest['binary_sha256'], 'records': records,
         'scope': 'Fixed A1:D6 observations independent of production selection. Current saved/rebuilt rendering only; no future editing-equivalence or corpus-completion claim.'}
path = BASE / 'empty-fill-v61-independent-native-proof-20261201.json'
assert not path.exists()
path.write_text(json.dumps(proof, indent=2))
print(json.dumps(proof), flush=True)
