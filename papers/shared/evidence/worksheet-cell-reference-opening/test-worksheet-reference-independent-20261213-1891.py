"""Independent controls for bounded worksheet operands and absolute markers."""
import json
from pathlib import Path
from worksheet_cell_reference_evidence_v1 import independent_worksheet_cell_reference
from absolute_local_formula_evidence_v1 import independent_absolute_local_expression

ROOT = Path('I:/deltasieve-work/post-icde2027/worksheet-cell-reference-prototype-20261213-1890')
SHEETS = ['Sheet1', '24241-02', "O'Brien", 'A B']
REFERENCE_POSITIVE = [
    'Sheet1!A1', "'24241-02'!$B$9", "'O''Brien'!B$9",
    "'A B'!$XFD1048576", 'sheet1!$A1',
]
REFERENCE_NEGATIVE = [
    'Unknown!A1', '[1]Sheet1!A1', "'[1]Sheet1'!A1",
    'Sheet1!A1:B2', 'Sheet1!A1,Sheet1!B2', 'Sheet1!#REF!',
    'Sheet1!A1+1', 'Sheet1:Sheet2!A1', 'Sheet1A1', 'Sheet1!A1,',
    'Sheet1!XFE1', 'Sheet1!A0', 'Sheet1!A1048577', 'Sheet1!A1Name',
    'SUM(Sheet1!A1)', 'Sheet1!Print_Area', 'Sheet1!$A$$1',
    'Sheet1!A1$', 'Sheet1!A:A',
]
ABSOLUTE_POSITIVE = [
    'D$35+1', '$D35+1', '$D$35+1', 'SUM($A$1:$B2)',
    '#REF!+$A$1', '$XFD$1048576',
]
ABSOLUTE_NEGATIVE = [
    '$TRUE', 'TR$UE', 'A1$', '$XFE$1', '$A$1048577', '$$A1',
    '$A$$1', 'SUM$($A1)', "'Sheet1'!$A1", 'Print_Area',
    'INDIRECT("$A1")', '#REF!$A1', '$A1Name', '$A1Print_Area',
]

def cases(positive, negative):
    return [dict(expression=text, expected=expected)
            for expected, items in [(True, positive), (False, negative)]
            for text in items]

references = cases(REFERENCE_POSITIVE, REFERENCE_NEGATIVE)
absolute = cases(ABSOLUTE_POSITIVE, ABSOLUTE_NEGATIVE)
for case in references:
    assert independent_worksheet_cell_reference(case['expression'], SHEETS) == case['expected'], case
for case in absolute:
    assert independent_absolute_local_expression(case['expression']) == case['expected'], case
with (ROOT / 'controls-input.json').open('x') as out:
    json.dump(dict(sheets=SHEETS, references=references, absolute=absolute), out, indent=2)
print('Independent controls pass:', len(references), 'references and', len(absolute), 'absolute operands.')
