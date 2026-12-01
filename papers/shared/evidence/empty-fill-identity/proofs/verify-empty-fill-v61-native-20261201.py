"""Verify the v61 guard without hiding an additional positive-control chart observation."""
import hashlib
import json
import time
from pathlib import Path

from PIL import Image

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
manifest_path = BASE / 'runtime-empty-fill-identity-v61-20261201.json'
manifest = json.loads(manifest_path.read_text())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_control(root_name, index, differences_expected):
    case = WORK / root_name / f'case-{index:06d}'
    receipt_path = case / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    assert receipt['differences'] > 0 if differences_expected else receipt['differences'] == 0
    for phase in ('native', 'retention'):
        assert receipt[phase]['returncode'] == 0
        assert receipt[phase]['job_counters']['active_processes'] == 0
    for path_key, hash_key in [('original', 'original_sha256'), ('sheetshrink', 'sheetshrink_sha256')]:
        assert digest(Path(receipt[path_key])) == receipt[hash_key]
    assert manifest['binary_sha256'] in receipt['binary_hashes'].values()

    retained = case / 'retained'
    bundle_path = retained / 'bundle.json'
    bundle = json.loads(bundle_path.read_text())
    for name, identity in {'report.json': bundle['report'], **bundle['images'], **bundle.get('artifacts', {})}.items():
        path = retained / name
        assert path.resolve().is_relative_to(retained.resolve())
        assert path.stat().st_size == identity['bytes'] and digest(path) == identity['sha256']
    report_path = retained / 'report.json'
    report = json.loads(report_path.read_text())
    assert report['capture_policy'] == 'targeted-content-grid-v61'
    observations = []
    for comparison in report['comparisons']:
        for finding in comparison.get('findings', []) + comparison.get('charts', []):
            if not finding.get('pixels_compared'):
                continue
            names = [finding.get('left_png', finding.get('left_image')),
                     finding.get('right_png', finding.get('right_image'))]
            images = []
            for name in names:
                with Image.open(retained / name) as image:
                    images.append(image.convert('RGBA'))
            raw_difference = (images[0].size != images[1].size
                              or images[0].tobytes() != images[1].tobytes())
            actual_difference = raw_difference
            margin_proof = None
            if raw_difference and finding.get('blank_margin_ignored'):
                # Independently check these horizontal blank-edge cases. Do not
                # call the validator's normalization code or ignore interior pixels.
                assert not finding.get('capture_extent_ignored') and not finding.get('empty_geometry_ignored')
                left_geometry, right_geometry = finding['left_geometry'], finding['right_geometry']
                assert left_geometry['comparison_core'] == right_geometry['comparison_core']
                assert (left_geometry['left'], left_geometry['top']) == (right_geometry['left'], right_geometry['top'])
                assert images[0].height == images[1].height
                width = min(image.width for image in images)
                common = [image.crop((0, 0, width, image.height)).tobytes() for image in images]
                assert common[0] == common[1]
                exterior_nonwhite = [
                    sum(pixel[3] != 0 and pixel != (255, 255, 255, 255)
                        for pixel in image.crop((width, 0, image.width, image.height)).getdata())
                    for image in images
                ]
                assert exterior_nonwhite == [0, 0]
                margin_proof = {'identical_common_prefix': True, 'same_measured_origin_and_core': True,
                                'common_width_pixels': width, 'exterior_nonwhite_pixels': exterior_nonwhite}
                actual_difference = False
            assert actual_difference == finding['pixels_differ']
            observations.append({
                'sheet': finding['sheet'], 'region': finding.get('cell', finding.get('chart')),
                'pixels_differ': actual_difference,
                'image_dimensions': [list(image.size) for image in images],
                'raw_pixels_or_extent_differ': raw_difference,
                'independent_blank_margin_proof': margin_proof,
                'native_geometry_differs': finding['geometry_differs'],
            })
    assert observations and any(item['pixels_differ'] for item in observations) == differences_expected
    if index == 992012:
        assert any(item['pixels_differ'] and item['sheet'] == 'Loaded_Constant_Speed_Regulated' for item in observations)
    if index == 992014:
        assert any(item['pixels_differ'] and item['region'] == 'Chart 2' for item in observations)
    if index == 992016:
        assert any(item['pixels_differ'] and item['sheet'] == 'Data' for item in observations)
    if index == 992013:
        changed = [item for item in observations if item['pixels_differ']]
        assert len(changed) == 1 and changed[0]['sheet'] == 'sigF(T) plot'
        assert changed[0]['image_dimensions'] == [[966, 590], [976, 637]]
        assert not changed[0]['native_geometry_differs']
    return {
        'index': index, 'receipt': str(receipt_path), 'receipt_sha256': digest(receipt_path),
        'report_sha256': digest(report_path), 'bundle_sha256': digest(bundle_path),
        'original_sha256': receipt['original_sha256'], 'candidate_sha256': receipt['sheetshrink_sha256'],
        'status': receipt['status'], 'observations': observations,
        'elapsed_seconds': receipt['finished'] - receipt['started'],
        'native_job_counters': receipt['native']['job_counters'],
        'transitions': report['transitions'],
        'xml_snapshot_statistics': report['xml_snapshot_statistics'],
    }


assert manifest['capture_policy'] == 'targeted-content-grid-v61'
assert digest(Path(manifest['runtime']) / 'deltasieve.exe') == manifest['binary_sha256']
assert manifest['tests_and_build'][0]['passed'] == 270
assert manifest['tests_and_build'][1]['passed'] == 22
assert all(record['returncode'] == 0 and record['job_counters']['active_processes'] == 0
           for record in manifest['tests_and_build'])
prior = json.loads((BASE / 'runtime-profile-capacity-v58-20261201.json').read_text())
changed_sources = [name for name, value in manifest['source_hashes'].items()
                   if prior['source_hashes'].get(name) != value]
assert all(name.startswith(r'excel-shrink-cli\src\regression\targeted_comparison') for name in changed_sources)
prior_assets = Path(prior['runtime']) / 'office-capture'
assets = Path(manifest['runtime']) / 'office-capture'
native_assets = {}
assert {path.relative_to(prior_assets) for path in prior_assets.rglob('*') if path.is_file()} == {
    path.relative_to(assets) for path in assets.rglob('*') if path.is_file()}
for path in prior_assets.rglob('*'):
    if path.is_file():
        relative = path.relative_to(prior_assets)
        assert digest(path) == digest(assets / relative)
        native_assets[relative.as_posix()] = digest(path)

records = [verify_control('empty-fill-v61-native-20261201', index, index in (992012, 992013, 992014, 992016))
           for index in range(992011, 992018)]
records.extend(verify_control('empty-fill-v61-chart-controls-20261201', index, False)
               for index in (992021, 992022))
initial = next(record for record in records if record['index'] == 992013)
repeat = next(record for record in records if record['index'] == 992022)
assert (initial['original_sha256'], initial['candidate_sha256']) == (repeat['original_sha256'], repeat['candidate_sha256'])
nfrl = next(record for record in records if record['index'] == 992017)
assert nfrl['xml_snapshot_statistics']['stylesheet_editor_metadata_qualifications']['redundant_empty_fill_apply_flag'] == 2
assert [transition['change_count'] for transition in nfrl['transitions']] == [6, 255, 1, 0, 0]
independent_path = BASE / 'empty-fill-v61-independent-native-proof-20261201.json'
independent = json.loads(independent_path.read_text())
assert independent['binary_sha256'] == manifest['binary_sha256']
assert independent['status'] == 'explicit_native_empty_fill_positive_and_red_fill_negative_verified'
for record in independent['records']:
    reference_path = Path(record['reference'])
    assert digest(reference_path) == record['reference_sha256']
    execution_path = reference_path.parent.parent / (record['name'] + '.receipt.json')
    assert digest(execution_path) == record['receipt_sha256']
    execution = json.loads(execution_path.read_text())
    assert execution['returncode'] == 0 and execution['job_counters']['active_processes'] == 0
    reference = json.loads(reference_path.read_text())
    assert reference['status'] == 'completed' and len(reference['regions']) == 1
    region = reference['regions'][0]
    decoded = []
    for image in region['images']:
        path = reference_path.parent / image['file']
        assert path.stat().st_size == image['bytes'] and digest(path) == image['sha256']
        with Image.open(path) as pixels:
            decoded.append((pixels.size, pixels.convert('RGBA').tobytes()))
    assert (decoded[0] != decoded[1]) == region['pixels_differ'] == record['expected_and_observed_difference']
inspection_path = BASE / 'empty-fill-v61-real-table-inspections-20261201-proof.json'
inspection = json.loads(inspection_path.read_text())
assert inspection['binary_sha256'] == manifest['binary_sha256']
assert [item['change_count'] for item in inspection['fixtures']] == [0, 0, 1, 1]
for item in inspection['fixtures']:
    assert digest(Path(item['log'])) == item['log_sha256']

proof = {
    'status': 'guard_controls_verified_with_additional_chart_finding_retained',
    'verified': time.time(), 'manifest_sha256': digest(manifest_path),
    'binary_sha256': manifest['binary_sha256'], 'changed_sources': changed_sources,
    'native_asset_files_unchanged_from_v58': len(native_assets),
    'native_asset_map_sha256': hashlib.sha256(json.dumps(native_assets, sort_keys=True).encode()).hexdigest(),
    'controls': records,
    'independent_reference_proof_sha256': digest(independent_path),
    'real_table_inspection_proof_sha256': digest(inspection_path),
    'additional_review_finding': {
        'case': 992013, 'sheet': 'sigF(T) plot', 'status': 'visual_review_required',
        'evidence': str(BASE / 'v61-chart-sheet-export-frame-investigation-20261201.json'),
        'note': 'One positive-control observation has different PNG extents despite equal reported native geometry. The exact-input repeat is equal. The initial finding remains unresolved and is not counted as a zero-difference comparison.',
    },
    'limitations': [
        'Two NFRL captures have unequal blank right margins; independently identical common prefixes and empty exteriors justify the existing scoped margin rule. Full PNG equality is not claimed for those two observations.',
        'Current rendering equivalence only; future edits to a named style can distinguish applyFill inheritance flags.',
        'The old NFRL allocation-failure attempt is censored, not a completed timing baseline.',
        'These development timings do not establish a general speedup or completion of corpus validation.',
        'No human-review labels or 48-hour stability claim were assigned.',
    ],
}
output = BASE / 'empty-fill-v61-native-qualification-proof-20261201.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
print(json.dumps({'proof': str(output), 'sha256': digest(output), 'native_controls': len(records)}), flush=True)
