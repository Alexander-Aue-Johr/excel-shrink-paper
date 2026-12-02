"""Exercise native empty-sheet materialization against real and changed archives."""
import json
import tempfile
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

from native_identity_materialization import verify_materialization, MAIN, REL
from native_assignment_release import digest

BASE = Path(__file__).parent
ROOT = Path('G:/deltasieve-work/post-icde2027/identity-com-native-batch0061-20261201/rebuild')
observations = []
for index in ('000103', '000179'):
    directory = ROOT / ('input-' + index)
    observations.append(verify_materialization(directory / 'source.xlsx', directory / 'converted.xlsx'))
source = ROOT / 'input-000103/source.xlsx'
saved = ROOT / 'input-000103/converted.xlsx'
with zipfile.ZipFile(saved) as archive:
    members = {name: archive.read(name) for name in archive.namelist()}
mutations = ('cell', 'empty_styled_row', 'drawing', 'extension', 'relationships',
             'sheet_name', 'sheet_visibility', 'bound_sheet_type', 'external_sheet', 'nested_view')
rejected = []
with tempfile.TemporaryDirectory(prefix='identity-materialization-', dir='G:/deltasieve-work/post-icde2027') as temp:
    directory = Path(temp).resolve()
    assert directory.parent == Path('G:/deltasieve-work/post-icde2027').resolve()
    for mutation in mutations:
        changed = dict(members)
        part = 'xl/worksheets/sheet3.xml'
        sheet = ET.fromstring(changed[part])
        if mutation == 'cell':
            data = sheet.find('{' + MAIN + '}sheetData')
            row = ET.SubElement(data, '{' + MAIN + '}row', r='1')
            ET.SubElement(row, '{' + MAIN + '}c', r='A1')
        elif mutation == 'empty_styled_row':
            ET.SubElement(sheet.find('{' + MAIN + '}sheetData'), '{' + MAIN + '}row', r='1', s='1')
        elif mutation == 'drawing':
            ET.SubElement(sheet, '{' + MAIN + '}drawing')
        elif mutation == 'extension':
            ET.SubElement(sheet, '{' + MAIN + '}extLst')
        elif mutation == 'relationships':
            changed['xl/worksheets/_rels/sheet3.xml.rels'] = b'<Relationships/>'
        elif mutation in ('sheet_name', 'sheet_visibility'):
            workbook = ET.fromstring(changed['xl/workbook.xml'])
            target = list(workbook.find('{' + MAIN + '}sheets'))[2]
            target.set('name' if mutation == 'sheet_name' else 'state', 'Changed' if mutation == 'sheet_name' else 'visible')
            changed['xl/workbook.xml'] = ET.tostring(workbook)
        elif mutation in ('bound_sheet_type', 'external_sheet'):
            relations = ET.fromstring(changed['xl/_rels/workbook.xml.rels'])
            index = 0 if mutation == 'bound_sheet_type' else 2
            workbook = ET.fromstring(changed['xl/workbook.xml'])
            rid = list(workbook.find('{' + MAIN + '}sheets'))[index].get('{' + REL + '}id')
            target = next(item for item in relations if item.get('Id') == rid)
            if mutation == 'bound_sheet_type':
                target.set('Type', REL + '/chartsheet')
            else:
                target.set('TargetMode', 'External')
            changed['xl/_rels/workbook.xml.rels'] = ET.tostring(relations)
        elif mutation == 'nested_view':
            view = sheet.find('{' + MAIN + '}sheetViews')[0]
            ET.SubElement(view, '{' + MAIN + '}extLst')
        changed[part] = ET.tostring(sheet)
        candidate = directory / (mutation + '.xlsx')
        with zipfile.ZipFile(candidate, 'w') as archive:
            for name, data in changed.items():
                archive.writestr(name, data)
        try:
            verify_materialization(source, candidate)
        except ValueError:
            rejected.append(mutation)
        else:
            raise AssertionError('Unsafe materialization admitted: ' + mutation)
assert len(rejected) == len(mutations)
proof = dict(status='passed', real_cases=observations, rejected=rejected,
             source_sha256=digest(BASE / 'native_identity_materialization.py'),
             test_sha256=digest(__file__), scope='Saved-sheet property guard. Caller must independently verify exact input identity and successful closed native rebuild; no paired pixels.')
with (BASE / 'native-identity-materialization-checks-20261202.json').open('x') as stream:
    json.dump(proof, stream, indent=2)
print(json.dumps(proof, indent=2))
