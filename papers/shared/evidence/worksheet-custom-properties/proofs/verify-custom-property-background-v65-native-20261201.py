"""Verify v65 native controls independently before allowing production admission."""
import hashlib
import json
import time
from pathlib import Path

from PIL import Image

BASE = Path(r'J:\deltasieve-work\post-icde2027\paper-aligned')
WORK = Path(r'G:\deltasieve-work\post-icde2027')
CONTROL_ROOT = WORK / 'custom-property-background-v65-native-20261201'
MANIFEST_PATH = BASE / 'runtime-custom-property-background-v65-20261201.json'
TARGET_SHEET = 'Lfd.Nr. 2010-2015_3'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_manifest():
    manifest = json.loads(MANIFEST_PATH.read_text())
    assert digest(Path(manifest['runtime']) / 'deltasieve.exe') == manifest['binary_sha256']
    assert manifest['capture_policy'] == 'targeted-content-grid-v65'
    assert manifest['tests_and_build'][0]['passed'] == 272
    assert manifest['tests_and_build'][1]['passed'] == 22
    for execution in manifest['tests_and_build']:
        assert execution['returncode'] == 0
        assert execution['job_counters']['active_processes'] == 0
    continuity = json.loads((BASE / 'custom-property-background-v65-source-continuity-20261201.json').read_text())
    assert not continuity['lifecycle_source_changes']
    return manifest


def verify_bundle(retained):
    bundle_path = retained / 'bundle.json'
    bundle = json.loads(bundle_path.read_text())
    identities = {'report.json': bundle['report'], **bundle['images'], **bundle.get('artifacts', {})}
    for relative, identity in identities.items():
        path = retained / relative
        assert path.resolve().is_relative_to(retained.resolve())
        assert path.stat().st_size == identity['bytes']
        assert digest(path) == identity['sha256']
    return bundle_path


def pixel_facts(retained, names, count_red, cache):
    key = (*names, count_red)
    if key in cache:
        return cache[key]
    images = []
    for name in names:
        path = retained / name
        assert path.resolve().is_relative_to(retained.resolve())
        with Image.open(path) as image:
            images.append(image.convert('RGBA'))
    left, right = images
    width, height = min(left.width, right.width), min(left.height, right.height)
    common_equal = left.crop((0, 0, width, height)).tobytes() == right.crop((0, 0, width, height)).tobytes()
    nonwhite = []
    for image in images:
        strips = [image.crop((width, 0, image.width, height)),
                  image.crop((0, height, image.width, image.height))]
        nonwhite.append(sum(pixel[3] != 0 and pixel != (255, 255, 255, 255)
                            for strip in strips for pixel in strip.getdata()))
    result = {
        'dimensions': [left.size, right.size],
        'raw_difference': left.size != right.size or not common_equal,
        'common_equal': common_equal,
        'nonwhite_exterior_pixels': nonwhite,
    }
    if count_red:
        result['exact_red_pixel_counts'] = [
            sum(pixel == (255, 0, 0, 255) for pixel in image.getdata())
            for image in images
        ]
    cache[key] = result
    return result


def independently_verify_white_margin(finding, facts):
    assert not finding.get('capture_extent_ignored')
    assert not finding.get('empty_geometry_ignored')
    left, right = finding['left_geometry'], finding['right_geometry']
    assert (left['left'], left['top']) == (right['left'], right['top'])
    left_core, right_core = left['comparison_core'], right['comparison_core']
    assert (left_core['left'], left_core['top']) == (right_core['left'], right_core['top'])
    for geometry, core in [(left, left_core), (right, right_core)]:
        assert core['width'] > 0 and core['height'] > 0
        assert geometry['left'] <= core['left'] and geometry['top'] <= core['top']
        assert core['left'] + core['width'] <= geometry['left'] + geometry['width']
        assert core['top'] + core['height'] <= geometry['top'] + geometry['height']
    # The existing white-edge rule allows unequal core sizes. Independently
    # compare the entire common rectangle and both right/bottom exteriors.
    assert facts['common_equal']
    assert facts['nonwhite_exterior_pixels'] == [0, 0]
    return {
        'common_pixels_equal': True,
        'nonwhite_exterior_pixels': facts['nonwhite_exterior_pixels'],
        'matching_origins_and_contained_cores': True,
    }


def verify_pixels(retained, finding, image_names, cache):
    names = [finding.get('left_png', finding.get('left_image')),
             finding.get('right_png', finding.get('right_image'))]
    assert all(name in image_names for name in names)
    facts = pixel_facts(retained, names, finding['sheet'] == TARGET_SHEET, cache)
    difference = facts['raw_difference']
    margin = None
    if difference and finding.get('blank_margin_ignored'):
        margin = independently_verify_white_margin(finding, facts)
        difference = False
    assert difference == finding['pixels_differ'], (finding['sheet'], finding.get('cell'))
    observation = {
        'sheet': finding['sheet'],
        'region': finding.get('cell', finding.get('chart')),
        'pixels_differ': difference,
        'raw_pixels_or_extent_differ': facts['raw_difference'],
        'dimensions': facts['dimensions'],
        'independent_white_margin': margin,
    }
    if 'exact_red_pixel_counts' in facts:
        observation['exact_red_pixel_counts'] = facts['exact_red_pixel_counts']
    return observation

def verify_control(index, manifest):
    root = WORK / 'custom-property-background-v65-finite-paint-native-r2-20261201' if index == 993005 else CONTROL_ROOT
    case = root / f'case-{index:06d}'
    receipt_path = case / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    for phase in ['native', 'retention']:
        assert receipt[phase]['returncode'] == 0
        assert receipt[phase]['job_counters']['active_processes'] == 0
    for path_key, hash_key in [('original', 'original_sha256'), ('sheetshrink', 'sheetshrink_sha256')]:
        assert digest(receipt[path_key]) == receipt[hash_key]
    assert manifest['binary_sha256'] in receipt['binary_hashes'].values()

    retained = case / 'retained'
    bundle_path = verify_bundle(retained)
    report_path = retained / 'report.json'
    report = json.loads(report_path.read_text())
    assert report['capture_policy'] == 'targeted-content-grid-v65'
    assert report['execution_strategy'] == 'paired-inplace-rebuild-v1'
    assert report['status'] == 'completed_with_limitations'
    assert report['check_performance'] == 'not_requested'
    assert report['workbook_inventory']['complete'] is True

    image_names = set(json.loads(bundle_path.read_text())['images'])
    pixel_cache = {}
    observations = []
    for comparison in report['comparisons']:
        assert comparison['left'] == 'OR' and comparison['right'] == 'SDR'
        for finding in comparison.get('findings', []) + comparison.get('charts', []):
            if finding.get('pixels_compared'):
                observations.append(verify_pixels(retained, finding, image_names, pixel_cache))
    expected_difference = index != 993001
    assert bool(receipt['differences']) == expected_difference
    assert any(item['pixels_differ'] for item in observations) == expected_difference
    target = [item for item in observations if item['sheet'] == TARGET_SHEET]
    if expected_difference:
        assert any(item['pixels_differ'] for item in target)
    if index == 993005:
        assert any(item['exact_red_pixel_counts'][1] > item['exact_red_pixel_counts'][0] for item in target)

    coverage = next(item for item in report['content_coverage'] if item['sheet'] == TARGET_SHEET)
    assert coverage['custom_properties_background_qualified']
    assert coverage['background_tail_sampling']
    assert coverage['content_envelope_with_one_cell_margin']['right'] < 100
    return {
        'index': index,
        'receipt': str(receipt_path),
        'receipt_sha256': digest(receipt_path),
        'report_sha256': digest(report_path),
        'bundle_sha256': digest(bundle_path),
        'original_sha256': receipt['original_sha256'],
        'candidate_sha256': receipt['sheetshrink_sha256'],
        'status': receipt['status'],
        'elapsed_seconds': receipt['finished'] - receipt['started'],
        'capture_counts': receipt['capture_counts'],
        'candidate_count': report['candidate_count'],
        'timings_ms': report['timings_ms'],
        'target_sheet_coverage': coverage,
        'observations': observations,
        'native_job_counters': receipt['native']['job_counters'],
    }


def main():
    manifest = verify_manifest()
    records = [verify_control(index, manifest) for index in [993001, 993002, 993005]]
    baseline_root = WORK / 'production-v61-worker7-next200-20261201/case-008842'
    baseline = json.loads((baseline_root / 'receipt.json').read_text())
    baseline_report = json.loads((baseline_root / 'retained/report.json').read_text())
    positive = records[0]
    assert (baseline['original_sha256'], baseline['sheetshrink_sha256']) == (
        positive['original_sha256'], positive['candidate_sha256'])
    proof = {
        'verified': time.time(),
        'status': 'native_positive_and_two_visible_negatives_verified',
        'binary_sha256': manifest['binary_sha256'],
        'build_manifest_sha256': digest(MANIFEST_PATH),
        'records': records,
        'baseline': {
            'receipt_sha256': digest(baseline_root / 'receipt.json'),
            'report_sha256': digest(baseline_root / 'retained/report.json'),
            'elapsed_seconds': baseline['finished'] - baseline['started'],
            'capture_counts': baseline['capture_counts'],
            'candidate_count': baseline_report['candidate_count'],
            'timings_ms': baseline_report['timings_ms'],
        },
        'actual_positive_input_control_indices': [993001],
        'scope': ('Measured completed repetitions of exact inputs. Native positive zero differences and injected '
                  'value/paint pixel negatives. Timing is a case study with differing cache/load conditions, '
                  'not an isolated throughput benchmark. No researcher review or whole-corpus/48hour completion claim.'),
    }
    target = BASE / 'custom-property-background-v65-native-qualification-proof-20261201.json'
    assert not target.exists()
    target.write_text(json.dumps(proof, indent=2))
    print(json.dumps({
        'status': proof['status'], 'proof': str(target),
        'baseline_seconds': proof['baseline']['elapsed_seconds'], 'new_seconds': positive['elapsed_seconds'],
        'baseline_regions': proof['baseline']['candidate_count'], 'new_regions': positive['candidate_count'],
    }))


if __name__ == '__main__':
    main()



