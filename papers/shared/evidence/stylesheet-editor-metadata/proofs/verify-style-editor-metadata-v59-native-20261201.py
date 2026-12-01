"""Independently bind v59 native controls and actual decoded pixel observations."""
import hashlib
import json
import time
from pathlib import Path

from PIL import Image, ImageChops

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
MANIFEST = BASE / 'runtime-style-editor-metadata-v59-20261201.json'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_control(root_name, index, expect_difference):
    case = WORK / root_name / f'case-{index:06d}'
    receipt_path = case / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    expected_status = 'completed_with_findings' if expect_difference else 'completed_no_differences'
    assert receipt['status'] == expected_status
    for phase in ('native', 'retention'):
        assert receipt[phase]['returncode'] == 0
        assert receipt[phase]['job_counters']['active_processes'] == 0
    for path_key, hash_key in [('original', 'original_sha256'), ('sheetshrink', 'sheetshrink_sha256')]:
        assert digest(Path(receipt[path_key])) == receipt[hash_key]

    retained = case / 'retained'
    bundle_path = retained / 'bundle.json'
    bundle = json.loads(bundle_path.read_text())
    report_path = retained / 'report.json'
    assert digest(report_path) == bundle['report']['sha256']
    for name, identity in {**bundle['images'], **bundle.get('artifacts', {})}.items():
        path = retained / name
        assert path.resolve().is_relative_to(retained.resolve())
        assert path.stat().st_size == identity['bytes']
        assert digest(path) == identity['sha256']

    report = json.loads(report_path.read_text())
    assert report['capture_policy'] == 'targeted-content-grid-v59'
    observations = []
    for comparison in report['comparisons']:
        for finding in comparison.get('findings', []) + comparison.get('charts', []):
            if not finding.get('pixels_compared'):
                continue
            left = finding.get('left_png', finding.get('left_image'))
            right = finding.get('right_png', finding.get('right_image'))
            with Image.open(retained / left) as left_image, Image.open(retained / right) as right_image:
                assert left_image.size == right_image.size
                different = ImageChops.difference(left_image.convert('RGB'), right_image.convert('RGB')).getbbox() is not None
            assert different == finding['pixels_differ']
            observations.append({
                'sheet': finding['sheet'],
                'region': finding.get('cell', finding.get('chart')),
                'pixels_differ': different,
                'blank_margin_ignored': finding.get('blank_margin_ignored', False),
            })
    assert observations
    assert any(item['pixels_differ'] for item in observations) == expect_difference
    if index == 992002:
        assert any(item['pixels_differ'] and item['sheet'] == 'Loaded_Constant_Speed_Regulated' for item in observations)
    if index == 992004:
        assert any(item['pixels_differ'] and item['region'] == 'Chart 2' for item in observations)
    return {
        'index': index,
        'receipt': str(receipt_path),
        'receipt_sha256': digest(receipt_path),
        'bundle_sha256': digest(bundle_path),
        'report_sha256': digest(report_path),
        'elapsed_seconds': receipt['finished'] - receipt['started'],
        'input_sha256': receipt['original_sha256'],
        'candidate_sha256': receipt['sheetshrink_sha256'],
        'observations': observations,
        'transitions': report['transitions'],
        'xml_snapshot_statistics': report['xml_snapshot_statistics'],
    }


manifest = json.loads(MANIFEST.read_text())
assert digest(Path(manifest['runtime']) / 'deltasieve.exe') == manifest['binary_sha256']
controls = [verify_control('style-editor-metadata-v59-native-20261201', index, index in (992002, 992004))
            for index in (992002, 992003, 992004, 992005)]
controls.append(verify_control('style-editor-metadata-v59-wave-repeat-20261201', 992006, False))
wave = controls[-1]
assert wave['xml_snapshot_statistics']['stylesheet_editor_metadata_qualifications'] == {
    'stylesheet_xr_editor_namespace': 4,
    'unused_stylesheet_x16r2_namespace': 4,
}
fixture_root = WORK / 'style-editor-metadata-v59-real-table-fixtures-20261201'
fixtures = []
for name, changes in [('saved', 0), ('font-negative', 1), ('known-fonts-negative', 1)]:
    log = fixture_root / (name + '.json')
    text = log.read_text()
    parsed = json.loads(text[text.index('{'):])
    assert parsed['cell_or_layout_changes'] == changes
    receipt = json.loads((fixture_root / (name + '.receipt.json')).read_text())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    fixtures.append({'name': name, 'change_count': changes, 'log_sha256': digest(log)})

proof = {
    'status': 'native_positive_and_visible_negative_controls_independently_verified',
    'verified': time.time(),
    'manifest_sha256': digest(MANIFEST),
    'binary_sha256': manifest['binary_sha256'],
    'controls': controls,
    'real_style_table_fixtures': fixtures,
    'limitations': [
        'The first Wave positive attempt timed out during open_batch; retained separately and not counted as passed.',
        'Case timings were observed under concurrent load, not a controlled general speedup experiment.',
        'Qualification applies to this guarded metadata rule, not whole-corpus completion or a 48-hour stability claim.',
        'No human-review labels or published artifacts were changed.',
    ],
}
output = BASE / 'style-editor-metadata-v59-native-qualification-proof-20261201.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
print(json.dumps({'proof': str(output), 'sha256': digest(output), 'controls': len(controls)}), flush=True)
