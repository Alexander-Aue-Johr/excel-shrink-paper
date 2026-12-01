"""Verify actual corrected outputs and every retained native-control artifact."""
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import re
import time
import numpy as np
from PIL import Image

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
spec = importlib.util.spec_from_file_location('audit', BASE / 'qualify-archive-evidence-20261201.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
name = 'font-usage-v55-sparse-tail-native-20261201'
state = json.loads((BASE / (name + '-state.json')).read_text())
assert state['status'] == 'attempts_completed'
manifest_path = BASE / 'runtime-original-font-usage-producer-v55-20261201.json'
manifest = json.loads(manifest_path.read_text())
producer = json.loads((BASE / 'font-usage-v55-producer-qualification-proof-20261201.json').read_text())
assert producer['producer_manifest_sha256'] == audit.digest(manifest_path)
assert producer['producer_binary_sha256'] == manifest['binary_sha256']
assert audit.digest(Path(manifest['runtime']) / 'sheetshrink.exe') == manifest['binary_sha256']
cell_root = WORK / 'font-usage-v55-producer-qualification-20261201'
cell_audit = json.loads((cell_root / 'cell-audit/summary.json').read_text())
assert cell_audit['total'] == 12
assert all(row['status'] == 'equal_cell_contents' and row['difference_records'] == 0 for row in cell_audit['pairs'])
assert all(json.loads((cell_root / (phase + '.receipt.json')).read_text())['job_counters']['active_processes'] == 0 for phase in ['producer', 'cell-audit'])
with gzip.open(BASE / (name + '-queue.jsonl.gz'), 'rt') as stream:
    rows = list(map(json.loads, stream))
assert len(rows) == 4
records = []
pixel_fingerprints = {}

def visible_pixel_fingerprint(path):
    """Independent exact check: fixed origin, transparent pixels normalized white."""
    if path in pixel_fingerprints:
        return pixel_fingerprints[path]
    with Image.open(path) as image:
        pixels = np.array(image.convert('RGBA'))
    painted = (pixels[:, :, 3] != 0) & np.any(pixels != 255, axis=2)
    if not painted.any():
        result = (0, 0, hashlib.sha256(b'').hexdigest())
    else:
        width = int(np.flatnonzero(painted.any(axis=0))[-1]) + 1
        height = int(np.flatnonzero(painted.any(axis=1))[-1]) + 1
        core = pixels[:height, :width].copy()
        core[core[:, :, 3] == 0] = 255
        result = (width, height, hashlib.sha256(core.tobytes()).hexdigest())
    pixel_fingerprints[path] = result
    return result

for row in rows:
    directory = WORK / name / f"case-{row['queue_index']:06}"
    receipt_path = directory / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    assert receipt['status'] == 'completed_no_differences' and receipt['differences'] == 0
    assert all(receipt[phase]['returncode'] == 0 and receipt[phase]['job_counters']['active_processes'] == 0 for phase in ['native', 'retention'])
    assert audit.digest(Path(row['original'])) == row['original_sha256'] == receipt['original_sha256']
    assert audit.digest(Path(row['sheetshrink'])) == row['sheetshrink_sha256'] == receipt['sheetshrink_sha256']
    report_path = directory / 'retained/report.json'
    report, missing = audit.verify_bundle(report_path)
    assert not missing and report['capture_policy'] == 'targeted-content-grid-v52'
    assert report['portable_report']['different_regions'] == 0
    assert report['capture_counts']['OR'] > 0
    assert report['capture_counts']['OR'] == report['capture_counts']['SDR']
    observations = []
    for comparison in report['comparisons']:
        observations.extend(comparison['findings'])
        observations.extend(comparison['charts'])
    assert observations
    blank_margin_checks = []
    for finding in observations:
        assert finding['pixels_compared'] is True
        assert finding['pixels_differ'] is False
        assert finding['geometry_differs'] is False
        assert finding['rendering_differs'] is False
        assert not any(finding.get(flag, False) for flag in ['capture_extent_ignored', 'empty_geometry_ignored', 'presence_differs'])
        if finding.get('blank_margin_ignored'):
            left = visible_pixel_fingerprint(directory / 'retained' / finding['left_png'])
            right = visible_pixel_fingerprint(directory / 'retained' / finding['right_png'])
            assert left == right, finding
            if left[0] or left[1]:
                assert all(finding['left_geometry'][axis] == finding['right_geometry'][axis] for axis in ['left', 'top']), finding
            blank_margin_checks.append({'sheet': finding['sheet'], 'range': finding['cell'],
                                        'normalized_visible_rgba_fingerprint': left,
                                        'proof': 'Both wholly blank, or matching measured origins and exact nonwhite-pixel rectangle; only right/bottom blank edges excluded.'})
    if row['corpus'] == 'enron':
        assert report['capture_counts']['OR:charts'] == report['capture_counts']['SDR:charts'] == 2
    if row['name'] == 'statistischer-bericht-pruefungen-2110420237005.xlsx':
        for lane in ['OR', 'SDR']:
            target = [item for item in report['capture_receipts'] if item['lane'] == lane and item['sheet'] == '21321-10']
            assert any((match := re.fullmatch(r'[A-Z]+(\d+):[A-Z]+(\d+)', item['range'])) and int(match[1]) <= 605 <= int(match[2]) for item in target)
    records.append({'name': row['name'], 'source_sha256': row['original_sha256'],
                    'candidate_sha256': row['sheetshrink_sha256'],
                    'elapsed_seconds': receipt['finished'] - receipt['started'],
                    'capture_counts': report['capture_counts'], 'all_bundle_files_verified': True,
                    'independently_verified_blank_edge_count': len(blank_margin_checks),
                    'blank_edge_checks': blank_margin_checks,
                    'native_and_retention_jobs_empty': True, 'differences': 0,
                    'receipt_sha256': audit.digest(receipt_path), 'report_sha256': audit.digest(report_path),
                    'bundle_sha256': audit.digest(directory / 'retained/bundle.json')})
proof = {'finished': time.time(), 'producer_binary_sha256': manifest['binary_sha256'],
         'producer_manifest_sha256': audit.digest(manifest_path), 'controls': records,
         'scope': 'Four actual v55 producer controls under unchanged v52 validator, not corpus-wide coverage. No capture-extent or empty-geometry exemptions. Blank right/bottom edges independently checked and counted; not full-canvas byte equality. Cohort admission still requires shadow audit.'}
output = BASE / 'font-usage-v55-native-control-proof-20261201.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
print(json.dumps(proof), flush=True)
