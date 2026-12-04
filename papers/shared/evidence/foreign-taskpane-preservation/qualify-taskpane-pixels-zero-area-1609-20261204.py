"""Separate independently equal image pairs from an explicitly zero-area observation."""
import copy
import hashlib
import json
import math
import time
from pathlib import Path

BASE = Path(__file__).parent
OUTPUT = BASE / 'taskpane-independent-pixels-zero-area-qualification-1609-20261204.json'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def is_equal_zero_area(finding):
    if finding.get('left_png') is not None or finding.get('right_png') is not None:
        return False
    if any(finding.get(key) is not False for key in ('pixels_compared', 'pixels_differ', 'geometry_differs', 'rendering_differs')):
        return False
    if finding.get('left_rendering') != 'zero-area-range' or finding.get('right_rendering') != 'zero-area-range':
        return False
    left, right = finding.get('left_geometry'), finding.get('right_geometry')
    if not isinstance(left, dict) or left != right or set(left) != {'left', 'top', 'width', 'height'}:
        return False
    if not all(type(value) in (int, float) and math.isfinite(value) and value >= 0 for value in left.values()):
        return False
    return left['width'] == 0 or left['height'] == 0


def main():
    assert not OUTPUT.exists()
    audit_path = BASE / 'taskpane-four-case-independent-pixels-1607-20261204.json'
    audit = json.loads(audit_path.read_bytes())
    assert audit['compared_image_pairs'] == 46 and audit['worksheet_pairs'] == 39 and audit['chart_pairs'] == 7
    assert len(audit['records']) == 46 and all(record['equal'] for record in audit['records'])
    for record in audit['records']:
        assert record['rgba_sha256'][0] == record['rgba_sha256'][1]
        assert record['dimensions'][0] == record['dimensions'][1]
    assert len(audit['non_image_observations']) == 1
    observation = audit['non_image_observations'][0]
    finding = observation['finding']
    assert is_equal_zero_area(finding)
    receipt_path = Path(observation['receipt'])
    receipt = json.loads(receipt_path.read_bytes())
    report_path = Path(receipt['retained_report'])
    report = json.loads(report_path.read_bytes())
    actual = [pair for pair in report['comparisons'] if (pair['left'], pair['right']) == ('OR', 'SDR')]
    assert len(actual) == 1 and actual[0]['findings'][observation['index']] == finding
    failures = []
    for label in ('positive_area', 'one_image', 'geometry_change', 'pixel_flag', 'pixels_compared', 'rendering', 'boolean_width', 'nonfinite_width'):
        bad = copy.deepcopy(finding)
        if label == 'positive_area':
            bad['left_geometry']['height'] = bad['right_geometry']['height'] = 1
        elif label == 'one_image':
            bad['right_png'] = 'missing.png'
        elif label == 'geometry_change':
            bad['right_geometry']['width'] += 1
        elif label == 'pixel_flag':
            bad['pixels_differ'] = True
        elif label == 'pixels_compared':
            bad['pixels_compared'] = True
        elif label == 'rendering':
            bad['left_rendering'] = 'captured'
        elif label == 'boolean_width':
            bad['left_geometry']['width'] = bad['right_geometry']['width'] = False
        else:
            bad['left_geometry']['width'] = bad['right_geometry']['width'] = float('nan')
        assert not is_equal_zero_area(bad), label
        failures.append(label)
    proof = dict(at=time.time(), status='forty_six_image_pairs_equal_one_equal_zero_area_observation_separate', independent_image_audit_sha256=digest(audit_path), independent_decoding_job_receipt_sha256=digest(Path('V:/deltasieve-work/post-icde2027/taskpane-four-case-pixel-audit-1608-20261204/measure-native-findings.receipt.json')), image_pairs=46, zero_area_observations=1, zero_area_report_sha256=digest(report_path), zero_area_finding=finding, rejected_counterexamples=failures, scope='The earlier audit exited nonzero because its blanket no-missing-image assertion did not distinguish a measured zero-height range. Its46 decoded full RGBA comparisons all agreed. This follow-up validates the existing zero-area observation, creates no pixels for it, preserves that failure record, and grants no unobserved-area equality, production admission or researcher review.')
    OUTPUT.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(dict(status=proof['status'], negative_controls=len(failures))))


if __name__ == '__main__':
    main()
