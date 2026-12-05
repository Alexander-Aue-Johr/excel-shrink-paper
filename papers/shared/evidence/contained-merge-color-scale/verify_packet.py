"""Verify this packet's file identities and all retained native image comparisons."""
import hashlib
import json
from pathlib import Path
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
    for entry in manifest['files']:
        path = confined(entry['path'])
        assert path.stat().st_size == entry['bytes'], entry['path']
        assert digest(path) == entry['sha256'], entry['path']
    total_pairs = 0
    outcomes = []
    for package in manifest['packages']:
        report_path = confined(package['report'])
        report = json.loads(report_path.read_bytes())
        receipt = json.loads((report_path.parent / 'receipt.json').read_bytes())
        bundle = json.loads((report_path.parent / 'bundle.json').read_bytes())
        assert digest(report_path) == bundle['report']['sha256']
        for phase in ['native', 'retention']:
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
        for family in ['images', 'artifacts']:
            for relative, entry in bundle[family].items():
                path = (report_path.parent / relative).resolve(strict=True)
                assert path.is_relative_to(report_path.parent)
                assert path.stat().st_size == entry['bytes']
                assert digest(path) == entry['sha256']
        pairs = 0
        differences = 0
        for comparison in report['comparisons']:
            assert not comparison.get('charts')
            for finding in comparison['findings']:
                assert finding['pixels_compared'] is True
                with Image.open(report_path.parent / finding['left_png']) as image:
                    left = image.convert('RGBA')
                with Image.open(report_path.parent / finding['right_png']) as image:
                    right = image.convert('RGBA')
                different = left.size != right.size or left.tobytes() != right.tobytes()
                assert different == finding['pixels_differ']
                left.close()
                right.close()
                pairs += 1
                differences += different
        assert bool(differences) == package['expected_different']
        if package['label'] == 'baseline':
            assert pairs == 1158
        elif package['label'] == '899005':
            assert pairs == 7
        else:
            assert pairs == 1
        total_pairs += pairs
        outcomes.append({'package':package['label'], 'pairs':pairs, 'different_pairs':differences})
    assert total_pairs == 1169
    print(json.dumps({'status':'passed', 'manifest_files':len(manifest['files']),
                      'full_RGBA_pairs':total_pairs, 'packages':outcomes}))


if __name__ == '__main__':
    main()
