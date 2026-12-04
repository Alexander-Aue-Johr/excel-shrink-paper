"""Independently decode every runtime106 worksheet image pair, including the real case."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
SOURCE = BASE / 'color-scale-candidate-native-qualification-1821-20261204.json'
ROOT = Path('V:/deltasieve-work/post-icde2027/color-scale-candidate-pixels-1823-20261204')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    ROOT.mkdir(exist_ok=False)
    qualification = json.loads(SOURCE.read_text(encoding='utf-8'))
    results = []
    for record in qualification['records']:
        report_path = Path(record['report'])
        assert sha(report_path) == record['report_sha256']
        report = json.loads(report_path.read_text(encoding='utf-8'))
        pair, = [comparison for comparison in report['comparisons']
                 if comparison['left'] == 'OR' and comparison['right'] == 'SDR']
        findings = []
        for finding in pair['findings']:
            if not finding['pixels_compared']:
                findings.append({'sheet': finding['sheet'], 'range': finding['cell'],
                                 'status': 'no_paired_images', 'raw_finding': finding})
                continue
            images, hashes = [], []
            for key in ('left_png', 'right_png'):
                path = report_path.parent / finding[key]
                assert path.resolve().is_relative_to(report_path.parent.resolve())
                identity = sha(path)
                with Image.open(path) as image:
                    images.append(image.convert('RGBA'))
                assert sha(path) == identity
                hashes.append(identity)
            left, right = images
            width, height = min(left.width, right.width), min(left.height, right.height)
            changed = np.any(np.asarray(left)[:height, :width] != np.asarray(right)[:height, :width], axis=2)
            count = int(changed.sum())
            ys, xs = np.where(changed)
            box = None if not count else [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
            findings.append({'sheet': finding['sheet'], 'range': finding['cell'],
                             'sizes': [left.size, right.size], 'image_sha256': hashes,
                             'changed_common_pixels': count, 'changed_common_bbox': box,
                             'exact_rgba_equal': left.size == right.size and count == 0,
                             'raw_pixels_differ': finding['pixels_differ']})
        decoded = [item for item in findings if 'exact_rgba_equal' in item]
        if record['name'] == 'changed-extremum.xlsx':
            assert any(item['changed_common_pixels'] > 0 and item['raw_pixels_differ'] for item in decoded)
        else:
            assert len(decoded) == record['regions']
            assert all(item['exact_rgba_equal'] for item in decoded)
        results.append({'name': record['name'], 'receipt_sha256': record['receipt_sha256'],
                        'report_sha256': record['report_sha256'], 'decoded_pairs': len(decoded),
                        'exact_equal_pairs': sum(item['exact_rgba_equal'] for item in decoded),
                        'findings': findings})
    proof = {'status': 'scoped_candidate_all_retained_pairs_independently_decoded',
             'source_sha256': sha(SOURCE), 'records': results,
             'scope': 'Only retained selected regions are compared. Omitted tails are '
                      'planning obligations, not measured image equality. No production '
                      'admission, universal preservation proof or researcher review.'}
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps([{key: record[key] for key in ('name', 'decoded_pairs', 'exact_equal_pairs')}
                      for record in results]))


if __name__ == '__main__':
    main()
