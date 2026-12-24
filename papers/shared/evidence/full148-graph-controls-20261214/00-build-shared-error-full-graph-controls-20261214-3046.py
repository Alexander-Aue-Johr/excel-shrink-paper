"""Prepare two macro-free formula-graph diagnostics without launching Excel."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import zipfile

BASE = Path(__file__).parent
ROOT = Path('C:/deltasieve-work/post-icde2027/shared-error-full-graph-controls-20261214-3046')
NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
ET.register_namespace('', NS)
ET.register_namespace('r', REL)


def tag(name):
    return '{' + NS + '}' + name


def xml(element):
    return ET.tostring(element, encoding='utf-8', xml_declaration=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def formula_inventory(payload):
    result = []
    for cell in ET.fromstring(payload).iter(tag('c')):
        formula = cell.find(tag('f'))
        if formula is not None:
            result.append((cell.get('r'), dict(formula.attrib), formula.text,
                           cell.get('t', 'n'), cell.findtext(tag('v'))))
    return result


def numeric_formula_sheet(source):
    """Keep exact formula nodes/caches and numeric inputs; omit source presentation."""
    sheet = ET.Element(tag('worksheet'))
    views = ET.SubElement(sheet, tag('sheetViews'))
    ET.SubElement(views, tag('sheetView'), workbookViewId='0')
    ET.SubElement(sheet, tag('sheetFormatPr'), defaultRowHeight='15')
    data = ET.SubElement(sheet, tag('sheetData'))
    for source_row in ET.fromstring(source).findall(tag('sheetData') + '/' + tag('row')):
        cells = []
        for cell in source_row.findall(tag('c')):
            if cell.get('t', 'n') not in ('n', 'e'):
                assert cell.find(tag('f')) is None
                continue
            if cell.find(tag('f')) is None and cell.find(tag('v')) is None:
                continue
            target = ET.Element(tag('c'), {k: v for k, v in cell.attrib.items()
                                          if k in ('r', 't')})
            for child in cell:
                assert child.tag in (tag('f'), tag('v'))
                target.append(deepcopy(child))
            cells.append(target)
        if cells:
            row = ET.SubElement(data, tag('row'), r=source_row.attrib['r'])
            row.extend(cells)
    result = xml(sheet)
    assert formula_inventory(result) == formula_inventory(source)
    return result


def baseline_sheet(text):
    sheet = ET.Element(tag('worksheet'))
    row = ET.SubElement(ET.SubElement(sheet, tag('sheetData')), tag('row'), r='1')
    cell = ET.SubElement(row, tag('c'), r='A1', t='inlineStr')
    ET.SubElement(ET.SubElement(cell, tag('is')), tag('t')).text = text
    return xml(sheet)


def make_package(source_members, styles, force_rebuild, baseline):
    content = ET.Element('{' + CT + '}Types')
    ET.SubElement(content, '{' + CT + '}Default', Extension='rels',
                  ContentType='application/vnd.openxmlformats-package.relationships+xml')
    ET.SubElement(content, '{' + CT + '}Default', Extension='xml', ContentType='application/xml')
    kinds = [('workbook.xml', 'sheet.main'), ('styles.xml', 'styles'),
             ('calcChain.xml', 'calcChain')]
    kinds.extend((f'worksheets/sheet{i}.xml', 'worksheet') for i in range(1, 7))
    for part, kind in kinds:
        ET.SubElement(content, '{' + CT + '}Override', PartName='/xl/' + part,
                      ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.' + kind + '+xml')
    workbook = ET.Element(tag('workbook'))
    ET.SubElement(ET.SubElement(workbook, tag('bookViews')), tag('workbookView'), activeTab='5')
    sheets = ET.SubElement(workbook, tag('sheets'))
    tabs = [('CDS_curves', '1', 'hidden'), ('BS_curves', '2', 'veryHidden'),
            ('Setup', '5', 'visible'), ('Yesterdays Curves', '4', 'visible'),
            ('Todays Curves', '3', 'visible'), ('Baseline', '6', 'visible')]
    relationships = ET.Element('{' + PKG + '}Relationships')
    for index, (name, sheet_id, state) in enumerate(tabs, 1):
        ET.SubElement(sheets, tag('sheet'), {
            'name': name, 'sheetId': sheet_id, 'state': state,
            '{' + REL + '}id': 'rId' + str(index),
        })
        ET.SubElement(relationships, '{' + PKG + '}Relationship', Id='rId' + str(index),
                      Type=REL + '/worksheet', Target=f'worksheets/sheet{index}.xml')
    flags = {'calcId': '191029'}
    if force_rebuild:
        flags.update(calcMode='auto', fullCalcOnLoad='1', forceFullCalc='1')
    ET.SubElement(workbook, tag('calcPr'), flags)
    for index, kind in [(7, 'styles'), (8, 'calcChain')]:
        ET.SubElement(relationships, '{' + PKG + '}Relationship', Id='rId' + str(index),
                      Type=REL + '/' + kind, Target=kind + '.xml')
    package_rels = ET.Element('{' + PKG + '}Relationships')
    ET.SubElement(package_rels, '{' + PKG + '}Relationship', Id='rId1',
                  Type=REL + '/officeDocument', Target='xl/workbook.xml')
    members = {'[Content_Types].xml': xml(content), '_rels/.rels': xml(package_rels),
               'xl/workbook.xml': xml(workbook), 'xl/_rels/workbook.xml.rels': xml(relationships),
               'xl/styles.xml': styles, 'xl/calcChain.xml': source_members['xl/calcChain.xml']}
    for index in range(1, 6):
        name = f'xl/worksheets/sheet{index}.xml'
        members[name] = numeric_formula_sheet(source_members[name])
    members['xl/worksheets/sheet6.xml'] = baseline_sheet(baseline)
    return members


def write_package(path, members):
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            ET.fromstring(payload)
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, payload)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None


def main():
    assert not ROOT.exists()
    census_path = BASE / 'shared-error-full-formula-graph-census-20261214-3045.json'
    census = json.loads(census_path.read_text(encoding='utf-8'))
    source = Path(census['records'][0]['source'])
    assert digest(source) == census['records'][0]['source_sha256']
    with zipfile.ZipFile(source) as archive:
        names = [f'xl/worksheets/sheet{i}.xml' for i in range(1, 6)] + ['xl/calcChain.xml']
        source_members = {name: archive.read(name) for name in names}
    seed = Path('G:/deltasieve-work/post-icde2027/shared-error-hint-fixture-20261214-2907/original.xlsx')
    with zipfile.ZipFile(seed) as archive:
        styles = archive.read('xl/styles.xml')
    assert sum(len(formula_inventory(source_members[name])) for name in names[:-1]) == 148
    assert len(ET.fromstring(source_members['xl/calcChain.xml'])) == 148
    ROOT.mkdir()
    cases = []
    for label, force in [('full-graph-calcid-only', False), ('full-graph-force-load', True)]:
        directory = ROOT / label
        directory.mkdir()
        left = make_package(source_members, styles, force, 'Original baseline outside target set')
        right = make_package(source_members, styles, force, 'Changed baseline outside target set')
        assert {name for name in left if left[name] != right[name]} == {'xl/worksheets/sheet6.xml'}
        original, candidate = directory / 'original.xlsx', directory / 'candidate.xlsx'
        write_package(original, left)
        write_package(candidate, right)
        request = directory / 'request.json'
        targets = [{'name': 'CDS_curves', 'stored_visibility': 'hidden'},
                   {'name': 'BS_curves', 'stored_visibility': 'veryHidden'}]
        request.write_text(json.dumps({'version': 2, 'worksheets': targets,
            'original_sha256': digest(original), 'default_sha256': digest(candidate)}, indent=2), encoding='utf-8')
        cases.append({'id': label, 'name': label + '.xlsx', 'corpus': 'synthetic',
            'original': str(original), 'candidate': str(candidate),
            'original_sha256': digest(original), 'candidate_sha256': digest(candidate),
            'worksheets': [dict(target, index=i) for i, target in enumerate(targets, 1)],
            'request': str(request), 'request_sha256': digest(request),
            'expect_difference': False, 'changed_part': 'xl/worksheets/sheet6.xml',
            'formula_cells': 148, 'calc_chain_entries': 148, 'force_load_flags': force})
    proof = {'at': time.time(), 'status': 'grouped_native_pilot_plan', 'pilot': cases,
        'source_sha256': digest(Path(__file__)), 'census_sha256': digest(census_path),
        'formula_source': str(source), 'formula_source_sha256': digest(source),
        'styles_seed_sha256': digest(seed), 'coverage_credit': False,
        'scope': 'Prepared, not executed. Exact148 source formula nodes/caches and numeric/error inputs, original148-entry chain and sheet IDs; minimal styles, source text/objects omitted, extra non-target baseline. Two calculation-flag controls. Not full corpus reproduction, native success, causal proof or a capture waiver.'}
    output = BASE / 'shared-error-full-graph-fixture-plan-20261214-3046.json'
    with output.open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, indent=2)
    print('Prepared two macro-free148-formula controls; no native comparison started.')


if __name__ == '__main__':
    main()
