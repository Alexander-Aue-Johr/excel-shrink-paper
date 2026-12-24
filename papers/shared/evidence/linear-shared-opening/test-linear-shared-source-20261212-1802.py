"""Independent row/column group controls and exact current source checks."""

import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from inactive_cache_alias_source_evidence_v13 import inspect
from linear_shared_formula_evidence_v1 import linear_shared_nodes
from singleton_shared_formula_evidence_v1 import S

ROOT = Path('I:/deltasieve-work/post-icde2027/linear-shared-prototype-20261212-1801')


def fixture(addresses, reference, expression='D37+D59'):
    root = ET.Element(S + 'worksheet')
    data = ET.SubElement(root, S + 'sheetData')
    rows = {}
    for index, address in enumerate(addresses):
        number = address.lstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
        if number not in rows:
            rows[number] = ET.SubElement(data, S + 'row', r=number)
        cell = ET.SubElement(rows[number], S + 'c', r=address)
        formula = ET.SubElement(cell, S + 'f', t='shared', si='0')
        if index == 0:
            formula.set('ref', reference)
            formula.text = expression
    return root


positive = [
    fixture(['D60'], 'D60'),
    fixture(['D60'], 'D60:D60'),
    fixture(['D60', 'E60', 'F60'], 'D60:F60'),
    fixture(['D60', 'D61', 'D62'], 'D60:D62'),
]
for root in positive:
    assert len(linear_shared_nodes(root)) == len(list(root.iter(S + 'f')))
negative = {
    'missing-member': fixture(['D60', 'F60'], 'D60:F60'),
    'duplicate-position': fixture(['D60', 'E60', 'E60'], 'D60:F60'),
    'outside-position': fixture(['D60', 'E60', 'G60'], 'D60:F60'),
    'two-dimensional': fixture(['D60', 'E60', 'D61', 'E61'], 'D60:E61'),
    'reversed': fixture(['D60', 'E60'], 'E60:D60'),
    'master-not-first': fixture(['E60', 'D60'], 'D60:E60'),
    'external-master': fixture(['D60', 'E60'], 'D60:E60', '[1]Sheet1!A1'),
    'indirect-master': fixture(['D60', 'E60'], 'D60:E60', 'INDIRECT("A1")'),
}
for label in ['follower-ref', 'follower-expression', 'second-master', 'unknown-attribute',
              'wrong-row', 'missing-master', 'ambiguous-owner', 'nested-formula']:
    root = copy.deepcopy(positive[2])
    formulas = list(root.iter(S + 'f'))
    if label == 'follower-ref':
        formulas[1].set('ref', 'E60')
    elif label == 'follower-expression':
        formulas[1].text = 'E37+E59'
    elif label == 'second-master':
        formulas[1].text = 'E37+E59'
        formulas[1].set('ref', 'E60:F60')
    elif label == 'unknown-attribute':
        formulas[0].set('ca', '1')
    elif label == 'wrong-row':
        root.find('.//' + S + 'row').set('r', '61')
    elif label == 'missing-master':
        formulas[0].text = None
    elif label == 'ambiguous-owner':
        root.find('.//' + S + 'c').append(copy.deepcopy(formulas[0]))
    else:
        ET.SubElement(formulas[0], S + 'v').text = '1'
    negative[label] = root
for label, root in negative.items():
    try:
        linear_shared_nodes(root)
    except ValueError:
        pass
    else:
        raise AssertionError(label)

actual = []
for row in json.loads((ROOT / 'inputs.json').read_bytes()):
    audit = inspect(row['source'], row['source_sha256'])
    counts = audit['formula_composition']['counts']
    assert counts['independent_shared_formulas'] == 8
    assert counts['independent_local_formulas'] == 1
    assert sum(counts.values()) == 9
    actual.append(dict(side=row['side'], audit=audit))
proof = dict(status='private_linear_shared_source_controls_passed_not_admitted',
             positive_groups=len(positive), rejected_groups=list(negative), actual=actual,
             scope='Independent source dependencies only; full package controls, native workflow and admission remain required.')
with (ROOT / 'source-controls-1802.json').open('x') as stream:
    json.dump(proof, stream, indent=2)
print('Four valid groups accepted, sixteen invalid groups rejected; both actual sources pass.')
