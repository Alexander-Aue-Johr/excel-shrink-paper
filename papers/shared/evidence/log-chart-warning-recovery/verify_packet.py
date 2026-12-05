"""Verify portable inputs, native receipts and complete retained image pairs."""

import hashlib
import json
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

from PIL import Image

ROOT = Path(__file__).resolve().parent


def local(name):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('Packet reference escapes its root')
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = json.loads((ROOT / 'manifest.json').read_bytes())
    for name, identity in manifest['files'].items():
        assert digest(local(name)) == identity, name
    cases = json.loads((ROOT / 'cases.json').read_bytes())
    assert len(cases) == 5
    image_pairs = 0
    observations = []
    for case in cases:
        receipt = json.loads(local(case['receipt']).read_bytes())
        for phase in ['native', 'retention']:
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
        for role, name in case['inputs'].items():
            assert digest(local(name)) == receipt[role + '_sha256']
        report_path = local(case['report'])
        report = json.loads(report_path.read_bytes())
        assert report['workbook_inventory']['original_sha256'] == receipt['original_sha256']
        changed = []
        warnings = 0
        pairs = 0
        for comparison in report['comparisons']:
            assert (comparison['left'], comparison['right']) == ('OR', 'SDR')
            for kind, left_key, right_key in [('findings', 'left_png', 'right_png'),
                                              ('charts', 'left_image', 'right_image')]:
                for region in comparison[kind]:
                    assert region['pixels_compared']
                    paths = [report_path.parent / region[key] for key in [left_key, right_key]]
                    assert all(path.resolve().is_relative_to(ROOT) for path in paths)
                    with Image.open(paths[0]) as source, Image.open(paths[1]) as candidate:
                        left, right = source.convert('RGBA'), candidate.convert('RGBA')
                        differs = left.size != right.size or left.tobytes() != right.tobytes()
                    assert differs == region['pixels_differ']
                    if differs:
                        changed.append((kind, region['sheet'], region.get('chart', region.get('cell'))))
                    warnings += sum(len(region.get(key, [])) for key in
                                    ['left_warning_acknowledgements', 'right_warning_acknowledgements'])
                    pairs += 1
        image_pairs += pairs
        index = case['case']
        if index in [897001, 34300]:
            assert pairs == 30 and not changed and warnings == 2
        elif index == 897002:
            assert not changed and warnings == 0
        elif index == 897003:
            assert changed == [('charts', 'Figure 4', 'Chart 1')] and warnings == 2
        elif index == 898001:
            assert ('charts', 'TEP-AR L', 'Chart 3') in changed
            assert any(item[0] == 'findings' for item in changed)
        observations.append({'case': index, 'pairs': pairs, 'changed': changed, 'warnings': warnings})

    namespace = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
                 'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart'}
    for role, expected in [('OR', '1.0734372394466702'), ('SDR', '9')]:
        with zipfile.ZipFile(ROOT / 'saved-source-control' / (role + '-rebuilt.xlsx')) as archive:
            sheet = ET.fromstring(archive.read('xl/worksheets/sheet2.xml'))
            assert sheet.find('.//s:c[@r="C7"]/s:v', namespace).text == expected
            chart = ET.fromstring(archive.read('xl/charts/chart2.xml'))
            reference = next(item for item in chart.findall('.//c:numRef', namespace)
                             if item.find('c:f', namespace).text == "'TEP-AR L'!$C$7:$Y$7")
            assert reference.find('c:numCache/c:pt/c:v', namespace).text == expected
    source_case = next(case for case in cases if case['case'] == 898001)
    control_case = next(case for case in cases if case['case'] == 897002)
    with zipfile.ZipFile(local(source_case['inputs']['sheetshrink'])) as mutated, \
            zipfile.ZipFile(local(control_case['inputs']['sheetshrink'])) as unchanged:
        changed_parts = [name for name in unchanged.namelist() if unchanged.read(name) != mutated.read(name)]
        assert changed_parts == ['xl/worksheets/sheet2.xml']
    print(json.dumps({'status': 'packet_verified', 'files': len(manifest['files']),
                      'full_rgba_pairs': image_pairs, 'observations': observations,
                      'scope': 'Recorded controls only; no native rerun, corpus completion or human review.'}))


if __name__ == '__main__':
    main()
