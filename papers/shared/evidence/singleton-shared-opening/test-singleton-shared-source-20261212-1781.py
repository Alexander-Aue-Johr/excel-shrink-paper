"""Exercise the independent grammar and structural guards before integration."""

import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from cache_literal_formula_source_evidence_v2 import inspect_literal_formula_composition
from singleton_shared_formula_evidence_v1 import (
    independent_local_expression, singleton_shared_nodes, S,
)

ROOT = Path('I:/deltasieve-work/post-icde2027/singleton-shared-prototype-20261212-1780')
positive = ['+B166-SUM(B150:B165)', 'B1', 'B1+1', '1-1', 'SUM(A1:B2)', '-1+B2', 'XFD1048576']
negative = ['INDIRECT("B1")', '[1]Sheet1!B1', 'Sheet1!B1', 'Print_Area',
            'SUM(B2:A1)', 'SUM(XFE1:XFE2)', 'XFE1', 'A1048577', 'B1+',
            '+', 'SUM(A1)', 'SUM(A1:A2,B1:B2)', 'B1&"x"', '1e3', 'TRUE', 'B1 B2']
for text in positive:
    assert independent_local_expression(text), text
for text in negative:
    assert not independent_local_expression(text), text

base = ET.fromstring('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="182"><c r="B182"><f t="shared" si="0" ref="B182">+B166-SUM(B150:B165)</f></c></row></sheetData></worksheet>')
assert len(singleton_shared_nodes(base)) == 1
explicit = copy.deepcopy(base)
explicit.find('.//' + S + 'f').set('ref', 'B182:B182')
assert len(singleton_shared_nodes(explicit)) == 1
mutations = [
    ('different-owner', 'ref', 'B181'),
    ('missing-follower', 'ref', 'B182:B183'),
    ('malformed-range', 'ref', 'B182:B182:B182'),
    ('unknown-attribute', 'ca', '1'),
    ('negative-index', 'si', '-1'),
    ('huge-index', 'si', '4294967296'),
]
rejections = []
for label, field, value in mutations:
    root = copy.deepcopy(base)
    root.find('.//' + S + 'f').set(field, value)
    try:
        singleton_shared_nodes(root)
    except ValueError:
        rejections.append(label)
    else:
        raise AssertionError(label)
for label in ['duplicate-cell', 'duplicate-formula', 'wrong-row', 'follower', 'external']:
    root = copy.deepcopy(base)
    row = root.find('.//' + S + 'row')
    cell = row.find(S + 'c')
    formula = cell.find(S + 'f')
    if label == 'duplicate-cell':
        row.append(copy.deepcopy(cell))
    elif label == 'duplicate-formula':
        cell.append(copy.deepcopy(formula))
    elif label == 'wrong-row':
        row.set('r', '181')
    elif label == 'follower':
        other = ET.SubElement(row, S + 'c', r='C182')
        ET.SubElement(other, S + 'f', t='shared', si='0')
    else:
        formula.text = '[1]Sheet1!B1'
    try:
        singleton_shared_nodes(root)
    except ValueError:
        rejections.append(label)
    else:
        raise AssertionError(label)

actual = []
for item in json.loads((ROOT / 'inputs.json').read_bytes()):
    audit = inspect_literal_formula_composition(item['source'], item['source_sha256'])
    assert audit['counts']['independent_local_formulas'] == 6
    assert audit['counts']['independent_shared_formulas'] == 1
    assert sum(audit['counts'].values()) == 7
    actual.append(dict(side=item['side'], audit=audit))
proof = dict(status='independent_singleton_source_controls_passed_not_admitted',
             expression_positive=len(positive), expression_negative=len(negative),
             structure_positive=2, structure_rejected=rejections, actual=actual,
             scope='Independent dependency proof only; no native verdict or runtime admission.')
with (ROOT / 'independent-source-controls-1781.json').open('x') as stream:
    json.dump(proof, stream, indent=2)
print('7 positive /16 negative expressions,2 structural positives/11 negatives; both actual sources verified.')
