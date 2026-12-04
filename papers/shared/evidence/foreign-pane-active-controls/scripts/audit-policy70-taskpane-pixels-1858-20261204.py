"""Decode candidate106 images and keep verified zero-area observations separate."""
import hashlib
import importlib.util
import json
from pathlib import Path
from PIL import Image

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
SOURCE = BASE / 'policy70-taskpane-native-package-qualification-1856-20261204.json'
OUTPUT = BASE / 'policy70-taskpane-independent-pixels-1858-20261204.json'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not OUTPUT.exists()
    spec = importlib.util.spec_from_file_location('zero_area', BASE / 'qualify-taskpane-pixels-zero-area-1609-20261204.py')
    zero = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(zero)
    proof = json.loads(SOURCE.read_bytes())
    assert len(proof['records']) == 4
    records = []
    zero_area = []
    for qualified in proof['records']:
        receipt_path = Path(qualified['receipt'])
        assert digest(receipt_path) == qualified['receipt_sha256']
        receipt = json.loads(receipt_path.read_bytes())
        report_path = Path(receipt['retained_report'])
        report = json.loads(report_path.read_bytes())
        assert report['capture_policy'] == 'targeted-content-grid-v70'
        pair, = [item for item in report['comparisons'] if (item['left'], item['right']) == ('OR', 'SDR')]
        for kind, field, image_keys in [('worksheet', 'findings', ('left_png', 'right_png')), ('chart', 'charts', ('left_image', 'right_image'))]:
            for index, finding in enumerate(pair.get(field, [])):
                if not all(finding.get(key) for key in image_keys):
                    assert kind == 'worksheet' and zero.is_equal_zero_area(finding)
                    zero_area.append({'receipt_sha256': qualified['receipt_sha256'], 'index': index, 'finding': finding})
                    continue
                images = [report_path.parent / finding[key] for key in image_keys]
                assert all(image.resolve().is_relative_to(report_path.parent.resolve()) for image in images)
                decoded = []
                for image_path in images:
                    with Image.open(image_path) as image:
                        decoded.append((image.size, image.convert('RGBA').tobytes()))
                assert decoded[0] == decoded[1], (receipt['name'], kind, index)
                records.append({'receipt_sha256': qualified['receipt_sha256'], 'kind': kind,
                                'sheet': finding.get('sheet'), 'index': index,
                                'dimensions': decoded[0][0], 'equal_rgba': True,
                                'encoded_sha256': [digest(path) for path in images],
                                'rgba_sha256': hashlib.sha256(decoded[0][1]).hexdigest()})
    assert records
    result = {'status': 'four_policy70_native_workflows_image_pairs_equal_zero_area_separate',
              'source_sha256': digest(SOURCE), 'decoded_pairs': len(records),
              'records': records, 'zero_area_observations': zero_area,
              'zero_area_helper_sha256': digest(BASE / 'qualify-taskpane-pixels-zero-area-1609-20261204.py'),
              'researcher_reviewed': False,
              'scope': 'Actual candidate106 retained image pairs only. Zero-area observations have no compared pixels. No general method admission, foreign add-in execution claim, unobserved-area equality or multi-day stability claim.'}
    OUTPUT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'status': result['status'], 'decoded_pairs': len(records), 'zero_area': len(zero_area)}))


if __name__ == '__main__':
    main()
