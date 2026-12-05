"""Verify portable inputs, closed jobs and every retained native image pair."""
import hashlib
import json
from pathlib import Path
import zipfile

from PIL import Image

ROOT = Path(__file__).parent.resolve()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def confined(relative):
    path = (ROOT / relative).resolve(strict=True)
    assert path.is_relative_to(ROOT) and path.is_file(), relative
    return path


def main():
    manifest = json.loads((ROOT / 'manifest.json').read_bytes())
    declared = set()
    for entry in manifest['files']:
        assert entry['path'] not in declared
        declared.add(entry['path'])
        path = confined(entry['path'])
        assert path.stat().st_size == entry['bytes']
        assert digest(path) == entry['sha256']
    actual = {path.relative_to(ROOT).as_posix() for path in ROOT.rglob('*') if path.is_file()}
    assert actual == declared | {'manifest.json'}

    cases = json.loads((ROOT / 'cases.json').read_bytes())['cases']
    assert [case['index'] for case in cases] == [899501, 899502, 899503]
    outcomes = []
    for case in cases:
        report_path = confined(case['report'])
        report = json.loads(report_path.read_bytes())
        receipt = json.loads(confined(case['receipt']).read_bytes())
        bundle = json.loads((report_path.parent / 'bundle.json').read_bytes())
        assert digest(report_path) == bundle['report']['sha256']
        assert receipt['status'] == case['expected_status']
        for phase in ['native', 'retention']:
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
        for role, entry in case['inputs'].items():
            assert digest(confined(entry['path'])) == entry['sha256'] == receipt[role + '_sha256']
        for family in ['images', 'artifacts']:
            for relative, entry in bundle[family].items():
                path = (report_path.parent / relative).resolve(strict=True)
                assert path.is_relative_to(report_path.parent)
                assert path.stat().st_size == entry['bytes'] and digest(path) == entry['sha256']
        assert report['capture_policy'] == 'targeted-content-grid-v71'
        assert len(report['comparisons']) == 1
        comparison = report['comparisons'][0]
        assert comparison['left'] == 'OR' and comparison['right'] == 'SDR'
        pairs = []
        for item in comparison['charts'] + comparison['findings']:
            left = item.get('left_image', item.get('left_png'))
            right = item.get('right_image', item.get('right_png'))
            if not left or not right:
                continue
            assert item['pixels_compared'] is True
            with Image.open(report_path.parent / left) as image:
                size = image.size
                left_pixels = image.convert('RGBA').tobytes()
            with Image.open(report_path.parent / right) as image:
                assert image.size == size
                right_pixels = image.convert('RGBA').tobytes()
            # Compare complete four-byte RGBA pixels, including alpha.
            count = sum(a != b for a, b in zip(
                memoryview(left_pixels).cast('I'), memoryview(right_pixels).cast('I')))
            assert bool(count) == item['pixels_differ']
            pairs.append({'sheet': item['sheet'], 'chart': item.get('chart'), 'changed_pixels': count})
        if case['index'] in [899501, 899502]:
            chart = next(pair for pair in pairs
                         if pair['sheet'] == 'Payoffs & MR Analysis' and pair['chart'] == 'Chart 2')
            assert chart['changed_pixels'] == (1585 if case['index'] == 899501 else 0)
        if case['index'] != 899501:
            assert all(pair['changed_pixels'] == 0 for pair in pairs)
        outcomes.append({'index': case['index'], 'pairs': len(pairs),
                         'different_pairs': sum(pair['changed_pixels'] > 0 for pair in pairs)})
    assert sum(case['pairs'] for case in outcomes) == 20

    corrected = confined(cases[1]['inputs']['sheetshrink']['path'])
    negative = confined(cases[0]['inputs']['sheetshrink']['path'])
    with zipfile.ZipFile(corrected) as left, zipfile.ZipFile(negative) as right:
        assert left.namelist() == right.namelist()
        changed = [name for name in left.namelist() if left.read(name) != right.read(name)]
        assert changed == ['xl/worksheets/sheet1.xml']
        token = b'<c r="E4" s="20"/>'
        original = left.read(changed[0])
        assert original.count(token) == 1
        assert original.replace(token, b'', 1) == right.read(changed[0])

    before = confined('source/baseline-runtime/TargetedChartWarningMonitor.psm1').read_bytes()
    maintained = confined('source/baseline-maintained/TargetedChartWarningMonitor.psm1').read_bytes()
    assert before.replace(b'\r\n', b'\n') == maintained.replace(b'\r\n', b'\n')
    failed = json.loads(confined('failed-attempt/receipt.json').read_bytes())
    assert failed['status'] == 'incomplete_requires_investigation'
    assert 'ready.json' in failed['failure']['error']
    assert failed['native']['job_counters']['active_processes'] == 0
    print(json.dumps({'status': 'passed', 'manifest_files': len(declared),
                      'full_rgba_pairs': 20, 'outcomes': outcomes,
                      'scope': 'Recorded evidence only; no Excel replay, corpus completion or 48-hour claim.'}))


if __name__ == '__main__':
    main()
