"""Independently check the frozen CLI's volatile paths against actual saved XML."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import time
import zipfile
import xml.etree.ElementTree as ET

from openpyxl.formula import Tokenizer
from openpyxl.formula.translate import Translator
from openpyxl.utils.cell import coordinate_to_tuple, range_boundaries

BASE = Path(__file__).parent
CASE = Path('G:/deltasieve-work/post-icde2027/vc3918-74f918894dbbea1103a91f47a99df3d987a3558f255bee0453fc1d37017551b0/comparison')
AUDIT = Path('G:/deltasieve-work/post-icde2027/treatment-wetlands-cell-audit-20261216-3954/audit/pair-000001.json')
OUTPUT = BASE / 'treatment-wetlands-independent-path-audit-20261216-3955.json'
NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@lru_cache(maxsize=16384)
def tokens(formula):
    return tuple(Tokenizer('=' + formula).items)


def literal_edge(formula, sheet, next_sheet, next_cell):
    row, col = coordinate_to_tuple(next_cell)
    for token in tokens(formula):
        if token.type != 'OPERAND' or token.subtype != 'RANGE':
            continue
        reference = token.value
        target_sheet = sheet
        if '!' in reference:
            target_sheet, reference = reference.rsplit('!', 1)
            if target_sheet.startswith("'") and target_sheet.endswith("'"):
                target_sheet = target_sheet[1:-1].replace("''", "'")
        if target_sheet != next_sheet or any(c in reference for c in '[]!, '):
            continue
        try:
            left, top, right, bottom = range_boundaries(reference)
        except ValueError:
            continue
        if None not in (left, top, right, bottom) and left <= col <= right and top <= row <= bottom:
            return True
    return False


def actual_rand_call(formula):
    parts = tokens(formula)
    return any(token.type == 'FUNC' and token.subtype == 'OPEN' and token.value.upper() == 'RAND(' and index + 1 < len(parts) and parts[index + 1].type == 'FUNC' and parts[index + 1].subtype == 'CLOSE' for index, token in enumerate(parts))


def read_saved(path):
    with zipfile.ZipFile(path) as package:
        part = package.getinfo('xl/worksheets/sheet5.xml')
        assert part.file_size < 64 * 2**20
        tree = ET.fromstring(package.read(part))
    cells = {c.attrib['r']: c for c in tree.findall('.//s:sheetData/s:row/s:c', NS)}
    masters = {}
    for address, cell in cells.items():
        formula = cell.find('s:f', NS)
        if formula is not None and formula.attrib.get('t') == 'shared' and formula.text:
            key = formula.attrib['si']
            assert key not in masters
            masters[key] = (address, formula.text, formula.attrib['ref'])
    result = {}
    for address, cell in cells.items():
        formula = cell.find('s:f', NS)
        text = None
        if formula is not None:
            text = formula.text
            if formula.attrib.get('t') == 'shared' and not text:
                anchor, expression, area = masters[formula.attrib['si']]
                assert literal_edge(area, 'Figure 2', 'Figure 2', address)
                text = Translator('=' + expression, origin=anchor).translate_formula(address)[1:]
        result[address] = {'formula': text, 'value': cell.findtext('s:v', None, NS)}
    return result


def main():
    assert not OUTPUT.exists()
    controls = [
        literal_edge('SUM($A$1:B3)', 'S', 'S', 'B2'),
        not literal_edge('SUM($A$1:B3)', 'S', 'S', 'C2'),
        not literal_edge('"A1"', 'S', 'S', 'A1'),
        not literal_edge('INDIRECT("A1")', 'S', 'S', 'A1'),
        not literal_edge("'Other'!A1", 'S', 'S', 'A1'),
        literal_edge("'Other'!A1", 'S', 'Other', 'A1'),
        actual_rand_call('NORM.INV(RAND(),$A1,$B1)'),
        not actual_rand_call('"RAND()"'),
        not actual_rand_call('RAND(A1)'),
    ]
    assert all(controls)
    left_path, right_path = CASE / 'OR-rebuilt.xlsx', CASE / 'SDR-rebuilt.xlsx'
    left, right = read_saved(left_path), read_saved(right_path)
    changed = {cell for cell in left.keys() | right.keys() if left.get(cell, {}).get('value') != right.get(cell, {}).get('value')}
    audit = json.loads(AUDIT.read_bytes())
    diagnosis = audit['formula_diagnostics']
    assert diagnosis['all_records_examined'] and audit['difference_records'] == len(changed) == 7770
    assert len(diagnosis['examples']) == len(changed)
    starts = set()
    edges = 0
    for example in diagnosis['examples']:
        assert example['changed_value_cells'] == 1 and example['coverage_complete']
        assert example['all_changed_values_have_volatile_dependency'] and not example['exclusive_cause_proven']
        paths = [item['path'] for item in example['examples'] if item['status'] == 'path_found']
        assert len(paths) == 1
        path = paths[0]
        start = path[0]['cell']
        assert start in changed and start not in starts
        starts.add(start)
        for node in path:
            assert node['sheet'] == 'Figure 2'
            a, z = left[node['cell']], right[node['cell']]
            assert a['formula'] == z['formula'] == node['formula'] == node['left_formula']
            assert a['value'] == node['left_value'] and z['value'] == node['right_value']
        for current, following in zip(path, path[1:]):
            assert literal_edge(current['formula'], current['sheet'], following['sheet'], following['cell'])
            edges += 1
        assert actual_rand_call(path[-1]['formula'])
    assert starts == changed
    paths = [Path(__file__), AUDIT, left_path, right_path]
    proof = {'at': time.time(), 'status': 'all7770_actual_saved_changes_have_independently_checked_rand_paths', 'changed_cells': len(changed), 'literal_dependency_edges_verified': edges, 'controls_passed': len(controls), 'bindings': {str(p): digest(p) for p in paths}, 'exclusive_visual_cause_proven': False, 'researcher_reviewed': False, 'review_label': 'Visual review required', 'scope': 'Shared formulas independently expanded using openpyxl, each diagnostic node checked against actual saved XML, every edge checked as a literal cell/range operand and each terminal as a real zero-argument RAND call. This proves syntactic volatile dependency of saved value changes, not exclusive visual causation or absence of other visual defects. Native report/images preserved.'}
    OUTPUT.write_text(json.dumps(proof, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: proof[key] for key in ('status', 'changed_cells', 'literal_dependency_edges_verified', 'controls_passed')}))


if __name__ == '__main__':
    main()
