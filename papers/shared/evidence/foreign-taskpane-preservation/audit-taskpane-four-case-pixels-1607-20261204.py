"""Independently decode retained candidate102 image pairs; do not infer unobserved pixels."""
import hashlib
import json
import time
from pathlib import Path
from PIL import Image

BASE = Path(__file__).parent
OUTPUT = BASE / 'taskpane-four-case-independent-pixels-1607-20261204.json'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    assert not OUTPUT.exists()
    proof_path = BASE / 'combined-taskpane-native-package-qualification-1553-20261204.json'
    proof = json.loads(proof_path.read_bytes())
    assert len(proof['records']) == 4
    records, missing = [], []
    for record in proof['records']:
        receipt_path = Path(record['receipt'])
        assert digest(receipt_path) == record['receipt_sha256']
        receipt = json.loads(receipt_path.read_bytes())
        report_path = Path(receipt['retained_report'])
        report = json.loads(report_path.read_bytes())
        for comparison in report['comparisons']:
            if (comparison['left'], comparison['right']) != ('OR', 'SDR'):
                continue
            for kind, field, keys in [('worksheet', 'findings', ('left_png', 'right_png')), ('chart', 'charts', ('left_image', 'right_image'))]:
                for index, finding in enumerate(comparison.get(field, [])):
                    if not all(finding.get(key) for key in keys):
                        missing.append(dict(receipt=str(receipt_path), kind=kind, index=index, finding=finding))
                        continue
                    paths = [report_path.parent / finding[key] for key in keys]
                    assert all(path.resolve().is_relative_to(report_path.parent.resolve()) for path in paths)
                    pixels = []
                    for path in paths:
                        with Image.open(path) as image:
                            pixels.append((image.size, image.convert('RGBA').tobytes()))
                    equal = pixels[0] == pixels[1]
                    records.append(dict(name=receipt['name'], kind=kind, index=index, sheet=finding.get('sheet'), encoded_image_sha256=[digest(path) for path in paths], dimensions=[list(value[0]) for value in pixels], rgba_sha256=[hashlib.sha256(value[1]).hexdigest() for value in pixels], equal=equal))
    all_equal = all(record['equal'] for record in records)
    result = dict(at=time.time(), status='all_retained_native_image_pairs_independently_equal' if all_equal and not missing else 'image_or_surface_differences_require_investigation', package_qualification_sha256=digest(proof_path), compared_image_pairs=len(records), worksheet_pairs=sum(record['kind'] == 'worksheet' for record in records), chart_pairs=sum(record['kind'] == 'chart' for record in records), records=records, non_image_observations=missing, scope='Independent full decoded dimensions and RGBA bytes of the actual retained captures only. No unobserved worksheet equality, source dependency completeness, foreign WebView loading, multi-day stability, production admission or researcher review inferred.')
    OUTPUT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(dict(status=result['status'], pairs=len(records), missing=len(missing))))
    assert all_equal and not missing


if __name__ == '__main__':
    main()
