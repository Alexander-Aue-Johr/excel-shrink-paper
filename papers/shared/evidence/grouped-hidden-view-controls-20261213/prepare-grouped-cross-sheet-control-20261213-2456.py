"""Change an outside precedent while keeping the observed formula unchanged."""
import copy
import json
from pathlib import Path
import time
import zipfile

from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/grouped-cross-sheet-control-20261213-2456')


def write_package(path, parts, infos):
    with zipfile.ZipFile(path, 'w') as package:
        for info in infos:
            package.writestr(copy.copy(info), parts[info.filename])


def main():
    ROOT.mkdir()
    previous = json.loads((BASE / 'grouped-native-contrasts-plan-20261213-2448.json').read_bytes())['pilot'][0]
    with zipfile.ZipFile(previous['original']) as package:
        infos = package.infolist()
        parts = {info.filename: package.read(info.filename) for info in infos}
    outside = 'xl/worksheets/sheet1.xml'
    target = 'xl/worksheets/sheet2.xml'
    for member in (outside, target):
        assert parts[member].count(b'</sheetData>') == 1
    parts[outside] = parts[outside].replace(
        b'</sheetData>', b'<row r="2"><c r="B2" t="n"><v>100</v></c></row></sheetData>')
    parts[outside] = parts[outside].replace(b'ref="A1:A1"', b'ref="A1:B2"')
    parts[target] = parts[target].replace(
        b'</sheetData>', b'<row r="3"><c r="B3"><f>Outside!B2</f><v></v></c></row></sheetData>')
    parts[target] = parts[target].replace(b'ref="A1:B2"', b'ref="A1:B3"')
    original, candidate = ROOT / 'original.xlsx', ROOT / 'outside-precedent-changed.xlsx'
    write_package(original, parts, infos)
    assert parts[outside].count(b'<v>100</v>') == 1
    changed = {**parts, outside: parts[outside].replace(b'<v>100</v>', b'<v>200</v>')}
    write_package(candidate, changed, infos)
    assert parts[target] == changed[target]
    request = dict(version=2,
                   worksheets=[{key: item[key] for key in ('name', 'stored_visibility')}
                               for item in previous['worksheets']],
                   original_sha256=digest(original), default_sha256=digest(candidate))
    request_path = ROOT / 'request.json'
    request_path.write_text(json.dumps(request, indent=2), encoding='utf-8')
    case = dict(id='outside-precedent-target-formula', name=candidate.name, corpus='synthetic',
                original=str(original), candidate=str(candidate), original_sha256=digest(original),
                candidate_sha256=digest(candidate), worksheets=previous['worksheets'],
                request=str(request_path), request_sha256=digest(request_path), expect_difference=True,
                changed_part=outside, unchanged_target_formula='First target!B3 = Outside!B2')
    plan = dict(at=time.time(), status='grouped_native_pilot_plan', pilot=[case], coverage_credit=False,
                scope='Outside precedent100->200; target formula bytes unchanged. Both require Full Rebuild.')
    (BASE / 'grouped-cross-sheet-plan-20261213-2456.json').write_text(
        json.dumps(plan, indent=2), encoding='utf-8')
    driver = (BASE / 'run-grouped-native-contrasts-20261213-2449.py').read_text(encoding='utf-8')
    driver = driver.replace('grouped-native-contrasts-20261213-2449', 'grouped-cross-sheet-native-20261213-2457')
    driver = driver.replace('grouped-native-contrasts-plan-20261213-2448.json', 'grouped-cross-sheet-plan-20261213-2456.json')
    driver = driver.replace("('gc2449-' + case['id'])", "('gx2457-' + case['id'])")
    (BASE / 'run-grouped-cross-sheet-native-20261213-2457.py').write_text(driver, encoding='utf-8')
    print('Prepared cross-sheet precedent positive control.')


if __name__ == '__main__':
    main()
