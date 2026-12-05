"""Independently verify all five private native merge controls and retained pixels."""
import hashlib
import json
from pathlib import Path
import time
from PIL import Image

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/qualification-v111-worker1-contained-merge-20261205')
OUT = BASE / 'bounded-merge-native-proof-2610-20261205.json'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not OUT.exists()
    fixtures_path = BASE / 'bounded-merge-native-fixtures-2601-20261205.json'
    fixtures = json.loads(fixtures_path.read_bytes())['fixtures']
    state_path = BASE / 'qualification-v111-worker1-contained-merge-20261205-state.json'
    state = json.loads(state_path.read_bytes())
    assert state['status'] == 'attempts_completed'
    build_path = BASE / 'bounded-merge-build-proof-2600-20261205.json'
    build = json.loads(build_path.read_bytes())
    for relative, identity in build['files'].items():
        assert digest(Path(build['runtime']) / relative) == identity
    rows = []
    for index, fixture in enumerate(fixtures, 899001):
        case = ROOT / f'case-{index:06d}'
        receipt_path = case / 'receipt.json'
        receipt = json.loads(receipt_path.read_bytes())
        for phase in ['native', 'retention']:
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
        for key, entry in zip(['original', 'sheetshrink'], fixture['files']):
            assert receipt[key + '_sha256'] == entry['sha256']
            assert digest(entry['path']) == entry['sha256']
        report_path = case / 'retained/report.json'
        bundle_path = case / 'retained/bundle.json'
        report = json.loads(report_path.read_bytes())
        bundle = json.loads(bundle_path.read_bytes())
        assert digest(report_path) == bundle['report']['sha256']
        for family in ['images', 'artifacts']:
            for relative, entry in bundle[family].items():
                path = (report_path.parent / relative).resolve(strict=True)
                assert path.is_relative_to(report_path.parent.resolve())
                assert digest(path) == entry['sha256']
        pairs = []
        for comparison in report['comparisons']:
            assert not comparison.get('charts')
            for finding in comparison['findings']:
                assert finding['pixels_compared']
                with Image.open(report_path.parent / finding['left_png']) as image:
                    left = image.convert('RGBA')
                with Image.open(report_path.parent / finding['right_png']) as image:
                    right = image.convert('RGBA')
                different = left.size != right.size or left.tobytes() != right.tobytes()
                pairs.append({'sheet':finding['sheet'], 'cell':finding['cell'],
                              'RGBA_different':different,
                              'reported_pixels_differ':finding['pixels_differ']})
                left.close()
                right.close()
                assert different == finding['pixels_differ']
        expected_difference = fixture['expected'] == 'visual_difference'
        assert any(pair['RGBA_different'] for pair in pairs) == expected_difference
        assert receipt['status'] == ('completed_with_findings' if expected_difference else 'completed_no_differences')
        row = {'index':index, 'name':fixture['name'], 'receipt':str(receipt_path),
               'receipt_sha256':digest(receipt_path), 'report':str(report_path),
               'report_sha256':digest(report_path), 'bundle_sha256':digest(bundle_path),
               'seconds':receipt['finished']-receipt['started'], 'pairs':pairs,
               'capture_counts':report['capture_counts'], 'researcher_reviewed':False}
        if index == 899005:
            assert len(pairs) == 7
            assert sum(pair['sheet'] == 'S8 - Pairwise Fst' for pair in pairs) == 1
            decisions = [decision for comparison in report['conditional_formatting']
                         for decision in comparison['decisions']
                         if decision['sheet'] == 'S8 - Pairwise Fst']
            row['NIST_S8_decisions'] = decisions
        rows.append(row)
    result = {'at':time.time(), 'status':'five_native_controls_and_all11_retained_RGBA_pairs_verified',
              'build_manifest_sha256':digest(build_path), 'fixtures_sha256':digest(fixtures_path),
              'state_sha256':digest(state_path), 'results':rows,
              'scope':'Four synthetic controls and one exact real input repeat. Not a new producer revision, general corpus equivalence, researcher review, or production admission.'}
    OUT.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'status':result['status'],'results':len(rows)}))


if __name__ == '__main__':
    main()
