"""Crop hash-verified native controls for the local development manuscripts."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PAPER = Path(__file__).resolve().parents[1]
OUTPUT = PAPER / 'papers/shared/figures'


def native_image(work, case, region, partner, provenance):
    report_path = work / case / 'comparison/reference.json'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    identity = report['regions'][region]['images'][partner]
    image_path = report_path.parent / identity['file']
    digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
    if digest != identity['sha256']:
        raise ValueError(f'Native image hash mismatch at {image_path}')
    provenance.append({'report': str(report_path), 'region_index': region,
                       'image': str(image_path), 'sha256': digest})
    with Image.open(image_path) as image:
        return image.convert('RGB')


def build(work):
    provenance = []
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 16)
    labels = ['Original', 'Earlier output', 'Corrected']
    chart_cases = [
        ('enron-nine-unresolved-controls-502/case-008', 0),
        ('enron-nine-unresolved-controls-502/case-008', 1),
        ('payoffs-escaped-name-native-522/case-001', 1),
    ]
    chart = Image.new('RGB', (570, 322), 'white')
    draw = ImageDraw.Draw(chart)
    for index, (case, partner) in enumerate(chart_cases):
        image = native_image(work, case, 0, partner, provenance)
        chart.paste(image.crop((570, 1050, 760, 1344)), (190 * index, 28))
        draw.text((190 * index + 4, 4), labels[index], fill='black', font=font)
    chart.save(OUTPUT / 'chart-format-regression.png', optimize=True)

    row_cases = [
        ('pruefungen-capture-boundary-controls-442/case-001', 2, 0),
        ('pruefungen-capture-boundary-controls-442/case-001', 2, 1),
        ('combined-baseline-native-controls-465/case-001', 1, 1),
    ]
    row = Image.new('RGB', (440, 147), 'white')
    draw = ImageDraw.Draw(row)
    for index, (case, region, partner) in enumerate(row_cases):
        image = native_image(work, case, region, partner, provenance)
        if image.height != 39:
            raise ValueError('Row capture geometry changed')
        row.paste(image.crop((0, 0, 320, 39)), (120, index * 49))
        draw.text((2, index * 49 + 12), labels[index], fill='black', font=font)
    row.save(OUTPUT / 'row-font-regression.png', optimize=True)
    manifest = {'sources': provenance, 'chart_crop': [570, 1050, 760, 1344],
                'row_crop': [0, 0, 320, 39], 'resampling': 'none',
                'scope': 'Recorded native reference regions. Corrected views are separate controlled runs.'}
    (OUTPUT / 'regression-images-provenance.json').write_text(
        json.dumps(manifest, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-root', type=Path, default=Path('G:/deltasieve-work/post-icde2027'))
    build(parser.parse_args().work_root)
