"""Inspect direct chart references across four saved states; retain unknowns."""
import copy
import hashlib
import json
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path('V:/deltasieve-work/post-icde2027/production-v97-worker2-batch0004-next6547-20261204')
OUT = Path('V:/deltasieve-work/post-icde2027/pending-chart-dependencies-1840-20261204')
NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def canonical(node):
    return ET.canonicalize(ET.tostring(node, encoding='unicode'))


def column_number(text):
    result = 0
    for letter in text:
        result = result * 26 + ord(letter) - 64
    return result


def column_letters(value):
    result = ''
    while value:
        value, remainder = divmod(value - 1, 26)
        result = chr(65 + remainder) + result
    return result


def inspect(path):
    with zipfile.ZipFile(path) as archive:
        workbook = ET.fromstring(archive.read('xl/workbook.xml'))
        relationships = {node.get('Id'): node.get('Target') for node in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))}
        sheets = {}
        for entry in workbook.find('s:sheets', NS):
            target = relationships[entry.get(REL)]
            part = target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/' + target)
            if '/worksheets/' not in part:
                continue
            sheet = ET.fromstring(archive.read(part))
            sheets[entry.get('name')] = {node.get('r'): node for node in sheet.findall('s:sheetData/s:row/s:c', NS)}
        styles = ET.fromstring(archive.read('xl/styles.xml'))
        xfs = list(styles.find('s:cellXfs', NS))
        tables = {name: list(styles.find('s:' + name, NS)) for name in ('fonts', 'fills', 'borders', 'cellStyleXfs')}
        formats = {node.get('numFmtId'): canonical(node) for node in styles.findall('s:numFmts/s:numFmt', NS)}
        charts = {}
        for part in sorted(archive.namelist()):
            if not part.startswith('xl/charts/chart') or not part.endswith('.xml'):
                continue
            raw = archive.read(part)
            chart = ET.fromstring(raw)
            formulas = [node.text for node in chart.iter() if node.tag.endswith('}f')]
            dependencies = {}
            unresolved = []
            for formula in formulas:
                match = re.fullmatch(r"(?:'((?:[^']|'')+)'|([^'!]+))!\$?([A-Z]+)\$?([0-9]+)(?::\$?([A-Z]+)\$?([0-9]+))?", formula or '')
                if not match:
                    unresolved.append({'formula': formula, 'reason': 'unrecognized_direct_reference'})
                    continue
                quoted, plain, c1, r1, c2, r2 = match.groups()
                sheet_name = quoted.replace("''", "'") if quoted else plain
                first_column, last_column = column_number(c1), column_number(c2 or c1)
                first_row, last_row = int(r1), int(r2 or r1)
                if sheet_name not in sheets or (last_row-first_row+1)*(last_column-first_column+1) > 100000:
                    unresolved.append({'formula': formula, 'reason': 'unknown_sheet_or_diagnostic_enumeration_budget'})
                    continue
                for row in range(first_row, last_row + 1):
                    for column in range(first_column, last_column + 1):
                        address = column_letters(column) + str(row)
                        key = sheet_name + '!' + address
                        cell = sheets[sheet_name].get(address)
                        if cell is None:
                            dependencies[key] = {'status': 'missing_explicit_cell_inheritance_unresolved'}
                            continue
                        style = xfs[int(cell.get('s', '0'))]
                        payload = copy.deepcopy(cell)
                        payload.attrib.pop('s', None)
                        resolved = {}
                        for attribute, table in [('fontId', 'fonts'), ('fillId', 'fills'), ('borderId', 'borders'), ('xfId', 'cellStyleXfs')]:
                            resolved[attribute] = canonical(tables[table][int(style.get(attribute, '0'))])
                        xf = copy.deepcopy(style)
                        for attribute in resolved:
                            xf.attrib.pop(attribute, None)
                        resolved['xf_properties'] = canonical(xf)
                        number_format = style.get('numFmtId', '0')
                        resolved['number_format'] = formats.get(number_format, 'builtin:' + number_format)
                        dependencies[key] = {'status': 'explicit_cell_inspected', 'payload': canonical(payload), 'format_dependencies': resolved}
            charts[part] = {'sha256': hashlib.sha256(raw).hexdigest(), 'formulas': formulas, 'dependencies': dependencies, 'unresolved': unresolved}
        return {'path': str(path), 'sha256': digest(path), 'charts': charts}


def main():
    OUT.mkdir()
    results = []
    for case in [9517, 10294, 20335]:
        directory = ROOT / f'case-{case:06d}'
        receipt = json.loads((directory / 'receipt.json').read_bytes())
        for phase in ('native', 'retention'):
            assert receipt[phase]['returncode'] == 0 and receipt[phase]['job_counters']['active_processes'] == 0
        names = ['original.before-save.xlsx', 'default.before-save.xlsx', 'OR-rebuilt.xlsx', 'SDR-rebuilt.xlsx']
        states = {name: inspect(directory / 'comparison' / name) for name in names}
        left, right = states['OR-rebuilt.xlsx']['charts'], states['SDR-rebuilt.xlsx']['charts']
        assert set(left) == set(right)
        summaries = []
        for part in left:
            a, b = left[part], right[part]
            changed = [key for key in sorted(set(a['dependencies']) | set(b['dependencies'])) if a['dependencies'].get(key) != b['dependencies'].get(key)]
            missing = sorted({key for side in [a, b] for key, value in side['dependencies'].items() if value['status'] != 'explicit_cell_inspected'})
            summaries.append({'part': part, 'all_four_chart_parts_equal': len({state['charts'][part]['sha256'] for state in states.values()}) == 1, 'direct_source_cells': len(a['dependencies']), 'changed_saved_dependencies': changed, 'missing_explicit_sources': missing, 'unresolved_formulas': a['unresolved'] + b['unresolved']})
        proof = {'case': case, 'receipt_sha256': digest(directory / 'receipt.json'), 'states': states, 'summary': summaries, 'researcher_reviewed': False, 'visual_review_required': True, 'exclusive_cause_proven': False, 'scope': 'Direct references and resolved explicit-cell components only. Does not resolve every inherited style, name, formula dependency or rendering context. No raw finding or verdict changed.'}
        (OUT / f'case-{case:06d}.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
        results.append({'case': case, 'summary': summaries})
    (OUT / 'summary.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(json.dumps(results))


if __name__ == '__main__':
    main()
