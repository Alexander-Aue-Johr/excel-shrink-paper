"""Preserve real E4/row605 contrasts in explicitly hidden diagnostic copies."""
import copy
import json
from pathlib import Path
import re
import time
import xml.etree.ElementTree as ET
import zipfile

from worksheet_view_package_evidence_v1 import digest, SHEET_TAG, NS

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/grouped-regression-controls-20261213-2458')
RID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
STATE = re.compile(rb'\sstate\s*=\s*([\'"])([^\'"]*)\1')


def prepare_copy(source, destination, requested):
    with zipfile.ZipFile(source) as raw:
        before = raw.read('xl/workbook.xml')
        root = ET.fromstring(before)
        sheets = root.findall('./{' + NS + '}sheets/{' + NS + '}sheet')
        tags = list(SHEET_TAG.finditer(before))
        assert len(tags) == len(sheets)
        targets = {target['name'] for target in requested}
        assert any(sheet.get('name') not in targets and sheet.get('state', 'visible') == 'visible'
                   for sheet in sheets)
        changed = before
        for index in reversed(range(len(sheets))):
            if sheets[index].get('name') not in targets:
                continue
            tag = tags[index]
            value = tag.group()
            matches = list(STATE.finditer(value))
            assert len(matches) <= 1
            if matches:
                match = matches[0]
                value = value[:match.start(2)] + b'hidden' + value[match.end(2):]
            else:
                end = len(value) - (2 if value.endswith(b'/>') else 1)
                value = value[:end] + b' state="hidden"' + value[end:]
            changed = changed[:tag.start()] + value + changed[tag.end():]
        after = ET.fromstring(changed)
        after_sheets = after.findall('./{' + NS + '}sheets/{' + NS + '}sheet')
        for index, sheet in enumerate(after_sheets):
            expected = dict(sheets[index].attrib)
            if sheet.get('name') in targets:
                expected['state'] = 'hidden'
            assert sheet.attrib == expected
        with zipfile.ZipFile(destination, 'w') as output:
            for info in raw.infolist():
                output.writestr(copy.copy(info), changed if info.filename == 'xl/workbook.xml'
                                else raw.read(info.filename))


def main():
    ROOT.mkdir()
    parent = json.loads((BASE / 'chartsheet-direct-first-private-native-plan-20261213-2207.json').read_bytes())
    cases = []
    for label, target_name in [('e4', 'Payoffs & MR Analysis'), ('row605', '21321-10')]:
        case = next(row for row in parent['pilot'] if row['id'] == label)
        for role in ('original', 'candidate'):
            assert digest(case[role]) == case[role + '_sha256']
        with zipfile.ZipFile(case['original']) as package:
            root = ET.fromstring(package.read('xl/workbook.xml'))
            sheets = root.findall('./{' + NS + '}sheets/{' + NS + '}sheet')
            relationships = ET.fromstring(package.read('xl/_rels/workbook.xml.rels'))
            types = {rel.get('Id'): rel.get('Type') for rel in relationships}
            ordinary = [(index + 1, sheet) for index, sheet in enumerate(sheets)
                        if types.get(sheet.get(RID), '').endswith('/worksheet')]
        selected = [(index, sheet) for index, sheet in ordinary if sheet.get('name') == target_name]
        assert len(selected) == 1 and len(ordinary) >= 3
        other = next((index, sheet) for index, sheet in ordinary if sheet.get('name') != target_name)
        selected.append(other)
        targets = [dict(name=sheet.get('name'), stored_visibility='hidden', index=index)
                   for index, sheet in selected]
        paths = {}
        for role in ('original', 'candidate'):
            destination = ROOT / (label + '-' + role + '.xlsx')
            prepare_copy(case[role], destination, targets)
            assert digest(case[role]) == case[role + '_sha256']
            paths[role] = destination
        request = dict(version=2,
                       worksheets=[{key: item[key] for key in ('name', 'stored_visibility')}
                                   for item in targets],
                       original_sha256=digest(paths['original']),
                       default_sha256=digest(paths['candidate']))
        request_path = ROOT / (label + '-request.json')
        request_path.write_text(json.dumps(request, indent=2), encoding='utf-8')
        cases.append(dict(id=label + '-grouped', name=paths['candidate'].name, corpus='diagnostic',
                          original=str(paths['original']), candidate=str(paths['candidate']),
                          original_sha256=request['original_sha256'], candidate_sha256=request['default_sha256'],
                          worksheets=targets, request=str(request_path), request_sha256=digest(request_path),
                          expect_difference=True, parent_case=case))
    plan = dict(at=time.time(), status='grouped_native_pilot_plan', pilot=cases, coverage_credit=False,
                scope='Private visibility contexts of known regression controls; corpus sources unchanged.')
    (BASE / 'grouped-regression-controls-plan-20261213-2458.json').write_text(
        json.dumps(plan, indent=2, ensure_ascii=True), encoding='utf-8')
    driver = (BASE / 'run-grouped-native-contrasts-20261213-2449.py').read_text(encoding='utf-8')
    driver = driver.replace('grouped-native-contrasts-20261213-2449', 'grouped-regression-native-20261213-2459')
    driver = driver.replace('grouped-native-contrasts-plan-20261213-2448.json', 'grouped-regression-controls-plan-20261213-2458.json')
    driver = driver.replace("('gc2449-' + case['id'])", "('gr2459-' + case['id'])")
    (BASE / 'run-grouped-regression-native-20261213-2459.py').write_text(driver, encoding='utf-8')
    print(json.dumps({'cases': [case['id'] for case in cases]}))


if __name__ == '__main__':
    main()
