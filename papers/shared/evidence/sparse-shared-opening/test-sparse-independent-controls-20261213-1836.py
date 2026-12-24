"""Reproduce both independent boundaries and bind their exact test inputs."""

import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from error_local_formula_evidence_v1 import independent_error_local_expression
from sparse_shared_formula_evidence_v2 import linear_shared_nodes

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/sparse-shared-prototype-20261213-1824')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


expressions = json.loads((ROOT / 'expression-controls.json').read_text(encoding='utf-8-sig'))
assert len(expressions) == 24
for row in expressions:
    assert independent_error_local_expression(row['expression']) is row['expected']
groups = json.loads((ROOT / 'gap-controls.json').read_text(encoding='utf-8-sig'))
assert len(groups) == 12
for row in groups:
    try:
        observed = len(linear_shared_nodes(ET.fromstring(row['xml'])))
    except ValueError:
        observed = 0
    assert observed == row['expected'], row['name']
paths = [Path(__file__), ROOT / 'expression-controls.json', ROOT / 'gap-controls.json',
         ROOT / 'UnusedPrintAliases.cs', ROOT / 'test.ps1', ROOT / 'test-error.ps1',
         BASE / 'error_local_formula_evidence_v1.py',
         BASE / 'sparse_shared_formula_evidence_v2.py',
         BASE / 'singleton_shared_formula_evidence_v1.py']
proof = dict(status='independent_error_and_empty_gap_controls_match_helper',
             expression_positive=9, expression_negative=15,
             gap_positive=2, gap_negative=10,
             bindings={str(path): digest(path) for path in paths},
             scope='Dependency predicates only. No native verdict, corpus credit or researcher review.')
with (ROOT / 'independent-controls-1836.json').open('x') as stream:
    json.dump(proof, stream, indent=2)
print('Independent error/gap predicates reproduce all36helper controls.')
