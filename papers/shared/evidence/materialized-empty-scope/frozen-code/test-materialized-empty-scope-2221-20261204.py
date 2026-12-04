"""Exercise materialized-empty scope guards using independently changed real saved states."""
import copy
import gzip
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import zipfile
import materialized_empty_sheet_scope_2220 as method

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/materialized-empty-scope-controls-2221-20261204')
OUT = BASE / 'materialized-empty-scope-controls-2221-20261204.json'
MAIN = method.MAIN
RID = method.RID
NAME = '03b609ee2c232e940bdc37a9fa3bd6e15fd6f3d108550da936f1fe0a682ec6ea.xlsx'


def patch_xml(path, part, mutate):
    require_owned(path)
    with zipfile.ZipFile(path) as source:
        entries = [(item, source.read(item.filename)) for item in source.infolist()]
        comment = source.comment
    rewritten = path.with_suffix('.rewritten.xlsx')
    assert not rewritten.exists()
    with zipfile.ZipFile(rewritten, 'w') as destination:
        destination.comment = comment
        for item, data in entries:
            if item.filename == part:
                xml = ET.fromstring(data)
                mutate(xml)
                data = ET.tostring(xml, encoding='utf-8', xml_declaration=True)
            destination.writestr(item, data)
    rewritten.replace(path)


def require_owned(path):
    assert path.resolve().is_relative_to(ROOT.resolve())


def change_report(directory, evidence, mutate):
    path = directory / 'retained/report.json'
    data = json.loads(path.read_bytes())
    mutate(data)
    path.write_text(json.dumps(data), encoding='utf-8')
    evidence['report_sha256'] = method.digest(path)


def add_cell(xml):
    data = xml.find('{' + MAIN + '}sheetData')
    row = ET.SubElement(data, '{' + MAIN + '}row', {'r':'1'})
    cell = ET.SubElement(row, '{' + MAIN + '}c', {'r':'A1'})
    ET.SubElement(cell, '{' + MAIN + '}v').text = '123'


def add_drawing(xml):
    ET.SubElement(xml, '{' + MAIN + '}drawing', {RID:'rId1'})


def add_relationship(directory):
    path = directory / 'comparison/SDR-rebuilt.xlsx'
    require_owned(path)
    with zipfile.ZipFile(path, 'a') as archive:
        archive.writestr('xl/worksheets/_rels/sheet8.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>')


def change_font(xml):
    xml.find('s:fonts/s:font/s:sz', method.NS).set('val', '72')


def change_fill(xml):
    xml.find('s:fills/s:fill/s:patternFill', method.NS).set('patternType', 'solid')


def change_border(xml):
    xml.find('s:borders/s:border/s:left', method.NS).set('style', 'thick')


def change_raw_declaration(directory, row, evidence):
    path = directory / 'comparison/default.before-save.xlsx'
    patch_xml(path, 'xl/workbook.xml', lambda xml: next(node for node in xml.find('s:sheets', method.NS) if node.get('name') == 'Code').set(RID, 'rIdMissing'))
    evidence['candidate_sha256'] = method.digest(path)


def main():
    assert not ROOT.exists() and not OUT.exists()
    with gzip.open(BASE / 'coverage-matrix-border-padding-1919-20261204-r7.jsonl.gz', 'rt', encoding='utf-8') as stream:
        row = next(row for row in map(json.loads, stream) if row['name'] == NAME)
    evidence = next(item for item in row['evidence_candidates'] if 'case-870029' in item['report'])
    source = Path(evidence['report']).parent.parent
    ROOT.mkdir()
    template = ROOT / 'baseline'
    (template / 'comparison').mkdir(parents=True)
    (template / 'retained').mkdir()
    for name in ('original.before-save.xlsx','default.before-save.xlsx','OR-rebuilt.xlsx','SDR-rebuilt.xlsx'):
        shutil.copyfile(source / 'comparison' / name, template / 'comparison' / name)
    shutil.copyfile(source / 'retained/report.json', template / 'retained/report.json')
    baseline = copy.deepcopy(evidence)
    baseline['report'] = str(template / 'retained/report.json')
    positive = method.qualify(row, baseline)
    assert positive['scope_resolved'], positive
    records = []
    mutations = [
        ('changed_cell', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx', 'xl/worksheets/sheet8.xml', add_cell)),
        ('drawing', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx', 'xl/worksheets/sheet8.xml', add_drawing)),
        ('unknown_root_attribute', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx', 'xl/worksheets/sheet8.xml', lambda x:x.set('{urn:unknown}risk','1'))),
        ('changed_extent', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx', 'xl/worksheets/sheet8.xml', lambda x:x.find('s:dimension',method.NS).set('ref','A1:B2'))),
        ('changed_view', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx', 'xl/worksheets/sheet8.xml', lambda x:x.find('s:sheetViews/s:sheetView',method.NS).set('showGridLines','0'))),
        ('changed_row_height', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx', 'xl/worksheets/sheet8.xml', lambda x:x.find('s:sheetFormatPr',method.NS).set('defaultRowHeight','72'))),
        ('relationships', lambda d,r,e: add_relationship(d)),
        ('font', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',change_font)),
        ('fill', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',change_fill)),
        ('border', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',change_border)),
        ('nonzero_default_reference', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',lambda x:x.find('s:cellXfs',method.NS)[0].set('fontId','1'))),
        ('font_environment', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',lambda x:x.find('s:fonts',method.NS).set('{urn:unknown}known','1'))),
        ('stylesheet_environment', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',lambda x:x.set('{urn:unknown}risk','1'))),
        ('theme', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/theme/theme1.xml',lambda x:x.set('name','different'))),
        ('raw_resolved_relationship', change_raw_declaration),
        ('incomplete_native', lambda d,r,e: change_report(d,e,lambda x:x['native_worksheet_inventories']['O']['inventory'].update(complete=False))),
        ('native_count', lambda d,r,e: change_report(d,e,lambda x:x['native_worksheet_inventories']['O']['inventory'].update(count=999))),
        ('native_order', lambda d,r,e: change_report(d,e,lambda x:x['native_worksheet_inventories']['SD']['inventory']['items'].reverse())),
        ('native_missing_name', lambda d,r,e: change_report(d,e,lambda x:x['native_worksheet_inventories']['SD']['inventory']['items'].pop())),
        ('incomplete_original', lambda d,r,e: change_report(d,e,lambda x:x['workbook_inventory'].update(complete=False))),
        ('unqualified_method', lambda d,r,e:e.update(methodology_status='unqualified')),
        ('different_obligation', lambda d,r,e:r.update(sheetshrink_validation_status='native_attempt_requires_investigation')),
        ('original_identity', lambda d,r,e:e.update(original_sha256='0'*64)),
        ('candidate_identity', lambda d,r,e:e.update(candidate_sha256='0'*64)),
        ('report_identity', lambda d,r,e:e.update(report_sha256='0'*64)),
        ('additional_issue', lambda d,r,e:r['output_sheet_declarations'][7].update(issue='unknown_metadata')),
        ('builtin_format_override', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',
            lambda x: ET.SubElement(ET.SubElement(x,'{' + MAIN + '}numFmts'), '{' + MAIN + '}numFmt', {'numFmtId':'0','formatCode':'0.0000'}))),
        ('unknown_stylesheet_section', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',
            lambda x: ET.SubElement(x,'{urn:unknown}fontEnvironment'))),
        ('inconsistent_style_count', lambda d,r,e: patch_xml(d/'comparison/SDR-rebuilt.xlsx','xl/styles.xml',
            lambda x:x.find('s:fonts',method.NS).set('count','999'))),
    ]
    for label, mutate in mutations:
        directory = ROOT / label
        shutil.copytree(template, directory)
        changed_row = copy.deepcopy(row)
        changed_evidence = copy.deepcopy(evidence)
        changed_evidence['report'] = str(directory / 'retained/report.json')
        mutate(directory, changed_row, changed_evidence)
        result = method.qualify(changed_row, changed_evidence)
        assert not result['scope_resolved'], (label, result)
        records.append(dict(label=label, result=result))
    with OUT.open('x', encoding='utf-8') as stream:
        json.dump(dict(status='one_real_positive_and_29_independent_negative_controls_passed',
                       helper_sha256=method.digest(BASE/'materialized_empty_sheet_scope_2220.py'),
                       baseline=positive, negative_controls=records,
                       scope='File-only cloned saved-state and evidence mutations. These are not new native comparisons or admitted coverage; original source files are untouched.'), stream, indent=2)
    print(json.dumps(dict(sha256=method.digest(OUT), negative_controls=len(records))))


if __name__ == '__main__':
    main()
