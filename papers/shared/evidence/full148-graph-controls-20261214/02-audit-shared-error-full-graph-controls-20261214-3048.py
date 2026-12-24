"""Independently check the prepared graph and reject incomplete fixture mutations."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import zipfile

BASE = Path(__file__).parent
NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
T = lambda name: '{' + NS + '}' + name


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_package(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        return {name: archive.read(name) for name in archive.namelist()}


def cells(payload):
    result = {}
    for cell in ET.fromstring(payload).iter(T('c')):
        if cell.get('t', 'n') not in ('n', 'e'):
            continue
        formula, value = cell.find(T('f')), cell.find(T('v'))
        if formula is None and value is None:
            continue
        assert cell.attrib['r'] not in result
        result[cell.attrib['r']] = {
            'type': cell.get('t', 'n'), 'value': None if value is None else value.text,
            'formula': None if formula is None else (dict(formula.attrib), formula.text),
        }
    return result


def verify(members, source, force):
    expected_names = {'[Content_Types].xml', '_rels/.rels', 'xl/workbook.xml',
                      'xl/_rels/workbook.xml.rels', 'xl/styles.xml', 'xl/calcChain.xml'}
    expected_names.update(f'xl/worksheets/sheet{i}.xml' for i in range(1, 7))
    assert set(members) == expected_names, 'Unexpected package parts'
    workbook = ET.fromstring(members['xl/workbook.xml'])
    sheet_ids = {}
    sheets = workbook.find(T('sheets'))
    assert [(s.get('name'), s.get('sheetId'), s.get('state')) for s in sheets] == [
        ('CDS_curves', '1', 'hidden'), ('BS_curves', '2', 'veryHidden'),
        ('Setup', '5', 'visible'), ('Yesterdays Curves', '4', 'visible'),
        ('Todays Curves', '3', 'visible'), ('Baseline', '6', 'visible')]
    for index, sheet in enumerate(sheets, 1):
        assert sheet.get('{' + R + '}id') == 'rId' + str(index)
        sheet_ids[sheet.get('sheetId')] = f'xl/worksheets/sheet{index}.xml'
    expected_flags = {'calcId': '191029'}
    if force:
        expected_flags.update(calcMode='auto', fullCalcOnLoad='1', forceFullCalc='1')
    assert workbook.find(T('calcPr')).attrib == expected_flags, 'Wrong calculation flags'
    relationships = ET.fromstring(members['xl/_rels/workbook.xml.rels'])
    assert len(relationships) == 8
    for index, relation in enumerate(relationships, 1):
        assert relation.get('TargetMode') is None, 'External relationship'
        assert relation.get('Id') == 'rId' + str(index)
        kind = 'worksheet' if index <= 6 else 'styles' if index == 7 else 'calcChain'
        target = f'worksheets/sheet{index}.xml' if index <= 6 else kind + '.xml'
        assert relation.get('Type') == R + '/' + kind and relation.get('Target') == target
    formulas = set()
    for index in range(1, 6):
        name = f'xl/worksheets/sheet{index}.xml'
        actual = cells(members[name])
        assert actual == cells(source[name]), 'Formula, cache or numeric-input mismatch'
        formulas.update((name, address) for address, cell in actual.items()
                        if cell['formula'] is not None)
    assert len(formulas) == 148
    assert members['xl/calcChain.xml'] == source['xl/calcChain.xml'], 'Changed source chain'
    chain_entries = []
    current_sheet_id = None
    for entry in ET.fromstring(members['xl/calcChain.xml']):
        current_sheet_id = entry.get('i', current_sheet_id)
        chain_entries.append((sheet_ids[current_sheet_id], entry.attrib['r']))
    assert len(chain_entries) == len(set(chain_entries)) == 148
    assert set(chain_entries) == formulas, 'Chain and formula membership differ'


def main():
    plan_path = BASE / 'shared-error-full-graph-fixture-plan-20261214-3046.json'
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    source_path = Path(plan['formula_source'])
    assert sha(source_path) == plan['formula_source_sha256']
    source = read_package(source_path)
    verified = []
    original_members = None
    for case in plan['pilot']:
        both = []
        for side in ('original', 'candidate'):
            path = Path(case[side])
            assert sha(path) == case[side + '_sha256']
            members = read_package(path)
            verify(members, source, case['force_load_flags'])
            both.append(members)
        assert {name for name in both[0] if both[0][name] != both[1][name]} == {
            'xl/worksheets/sheet6.xml'}
        verified.append(case['id'])
        if original_members is None:
            original_members = both[0]
    mutations = []
    for mutation in ('missing-exp', 'altered-shared-ref', 'missing-chain-entry',
                     'unexpected-force-flag', 'external-relationship'):
        changed = deepcopy(original_members)
        if mutation in ('missing-exp', 'altered-shared-ref'):
            name = 'xl/worksheets/sheet1.xml'
            tree = ET.fromstring(changed[name])
            cell = next(c for c in tree.iter(T('c'))
                        if c.get('r') == ('O38' if mutation == 'missing-exp' else 'E18'))
            formula = cell.find(T('f'))
            if mutation == 'missing-exp':
                cell.remove(formula)
            else:
                formula.set('ref', 'E18:E34')
        elif mutation == 'missing-chain-entry':
            name = 'xl/calcChain.xml'
            tree = ET.fromstring(changed[name])
            tree.remove(tree[-1])
        elif mutation == 'unexpected-force-flag':
            name = 'xl/workbook.xml'
            tree = ET.fromstring(changed[name])
            tree.find(T('calcPr')).set('forceFullCalc', '1')
        else:
            name = 'xl/_rels/workbook.xml.rels'
            tree = ET.fromstring(changed[name])
            tree[0].set('TargetMode', 'External')
        changed[name] = ET.tostring(tree, encoding='utf-8')
        try:
            verify(changed, source, False)
        except AssertionError as error:
            mutations.append({'mutation': mutation, 'rejected': True, 'reason': str(error)})
        else:
            raise AssertionError('Incomplete fixture mutation accepted: ' + mutation)
    proof = {'at': time.time(), 'plan_sha256': sha(plan_path),
        'checker_sha256': sha(Path(__file__)), 'verified_cases': verified,
        'rejected_mutations': mutations, 'native_executed': False, 'coverage_credit': False,
        'scope': 'Independent source formula/cache/numeric input inventory, exact chain, sheet IDs and closed package relationships; five negative mutations rejected. Presentation and source text deliberately omitted. No native result or causal timeout claim.'}
    output = BASE / 'shared-error-full-graph-fixture-audit-20261214-3048.json'
    with output.open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, indent=2)
    print('Two full-graph controls verified; five incomplete-fixture mutations rejected.')


if __name__ == '__main__':
    main()
