"""Independently compare retained fixed-value images; never assign reviews here."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

WORK = Path('G:/deltasieve-work/post-icde2027')
ROOT = WORK / 'sheetshrink-formula-saved-state-native-8556'
OUTPUT = WORK / 'sheetshrink-formula-saved-state-pixel-audit-8557.json'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def audit():
    fixtures = json.loads((WORK / 'sheetshrink-formula-frozen-copies-8555/results.json').read_bytes())
    results = []
    for fixture in fixtures:
        index = fixture['index']
        directory = ROOT / f'case-{index:02}'
        if index in (25, 26):
            directory = WORK / 'sheetshrink-formula-view-prepared-native-8570' / f'case-{index:02}'
        if not (directory / 'proof.json').exists():
            continue
        proof = json.loads((directory / 'proof.json').read_bytes())
        receipt = json.loads((directory / 'native-control.receipt.json').read_bytes())
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
        reference_path = Path(proof['reference'])
        assert sha(reference_path) == proof['reference_sha256']
        reference = json.loads(reference_path.read_bytes())
        assert reference['selection'] == 'explicit_saved_state_reference_plan'
        assert not reference['full_rebuild_performed'] and not reference['save_performed']
        assert reference['status'] == 'completed' and not reference['error']
        assert reference['original_observed_sha256'] == fixture['outputs']['left']['sha256']
        assert reference['default_observed_sha256'] == fixture['outputs']['right']['sha256']
        assert len(reference['regions']) == len(fixture['source']['findings'])
        for finding, region in zip(fixture['source']['findings'], reference['regions']):
            assert (finding['sheet'], finding['range']) == (region['sheet'], region['range'])
            arrays = []
            for binding in region['images']:
                path = reference_path.parent / binding['file']
                assert sha(path) == binding['sha256']
                with Image.open(path) as image:
                    arrays.append(np.array(image.convert('RGBA')))
            assert len(arrays) == 2 and region['original_rendered'] and region['default_rendered']
            left, right = arrays
            same_dimensions = left.shape == right.shape
            rows, columns = min(left.shape[0], right.shape[0]), min(left.shape[1], right.shape[1])
            delta = np.any(left[:rows, :columns] != right[:rows, :columns], axis=2)
            common_changed = int(delta.sum())
            extra_pixels = left.shape[0] * left.shape[1] + right.shape[0] * right.shape[1] - 2 * rows * columns
            same_geometry = region['original_geometry'] == region['default_geometry']
            exact = same_dimensions and common_changed == 0 and same_geometry
            results.append({'index': index, 'finding_id': finding['id'], 'book': fixture['book'],
                'sheet': region['sheet'], 'range': region['range'], 'reference': str(reference_path),
                'reference_sha256': sha(reference_path), 'source_report_sha256': fixture['source']['source_report_sha256'],
                'image_dimensions': [[array.shape[1], array.shape[0]] for array in arrays],
                'same_geometry': same_geometry, 'common_rgba_changed_pixels': common_changed,
                'extra_extent_pixels': extra_pixels, 'exact_native_equality': exact,
                'researcher_reviews_added': 0})
    result = {'completed_source_pairs': len({row['index'] for row in results}), 'total_source_pairs': 27,
        'assessed_regions': len(results), 'total_regions': 55,
        'exact_native_equal_regions': sum(row['exact_native_equality'] for row in results),
        'remaining_difference_regions': sum(not row['exact_native_equality'] for row in results),
        'researcher_reviews_added': 0, 'records': results}
    OUTPUT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in result.items() if key != 'records'}))


if __name__ == '__main__':
    audit()
