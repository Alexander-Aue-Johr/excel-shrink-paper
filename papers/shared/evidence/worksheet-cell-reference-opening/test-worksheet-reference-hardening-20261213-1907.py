"""Check catalogue pre-read bounds and reject external-looking sheet operands."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
import zipfile
from cache_local_formula_source_evidence_v11 import inspect_literal_formula_composition, PART_BUDGET
from worksheet_cell_reference_evidence_v2 import independent_worksheet_cell_reference

ROOT = Path('I:/deltasieve-work/post-icde2027/worksheet-reference-hardening-controls-20261213-1907')
ROOT.mkdir()
NAMESPACE = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
results = []

def fixture(name, payload):
    path = ROOT / (name + '.xlsx')
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('xl/workbook.xml', payload)
    return path

large = fixture('oversize-catalogue', b' ' * (PART_BUDGET + 1))
read_calls = []
original_read = zipfile.ZipFile.read

def observe_read(archive, member, *args, **kwargs):
    read_calls.append(getattr(member, 'filename', member))
    return original_read(archive, member, *args, **kwargs)

with patch.object(zipfile.ZipFile, 'read', observe_read):
    try:
        inspect_literal_formula_composition(large, hashlib.sha256(large.read_bytes()).hexdigest())
    except ValueError as error:
        assert 'catalogue inspection budget' in str(error)
    else:
        raise AssertionError('Oversize catalogue accepted')
assert read_calls == []
results.append(dict(name='oversize-before-entry-read', rejected=True, entry_reads=0))
for name, payload in [
    ('doctype', b'<!DOCTYPE workbook><workbook/>'),
    ('entity', b'<!ENTITY unsafe "x"><workbook/>'),
    ('nul-encoding', b'<workbook>\x00</workbook>'),
    ('invalid-utf8', b'<workbook>\xff</workbook>'),
]:
    path = fixture(name, payload)
    with patch('xml.etree.ElementTree.fromstring', side_effect=AssertionError('Parser entered before declaration guard')):
        try:
            inspect_literal_formula_composition(path, hashlib.sha256(path.read_bytes()).hexdigest())
        except ValueError:
            pass
        else:
            raise AssertionError(name)
    results.append(dict(name=name, rejected=True, parser_entered=False))
for expression, catalogue in [
    ("'[1]Sheet1'!A1", ['[1]Sheet1']),
    ("'Sheet[1]'!A1", ['Sheet[1]']),
]:
    assert independent_worksheet_cell_reference(expression, catalogue) is False
    results.append(dict(name='external-looking-known-name', expression=expression, rejected=True))
with (ROOT / 'controls.json').open('x') as out:
    json.dump(dict(status='private_pre_read_and_catalogue_controls_passed', controls=results, coverage_credit=False), out, indent=2)
print('Seven hardening controls pass; oversized workbook payload never read.')
