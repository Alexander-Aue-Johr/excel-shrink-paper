"""Create private real-package counterexamples for empty gaps/error operands."""

import copy
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('I:/deltasieve-work/post-icde2027/sparse-shared-prototype-20261213-1824')
DESTINATION = ROOT / 'package-controls-1827'
DESTINATION.mkdir()
source = json.loads((ROOT / 'inputs.json').read_bytes())[0]
original = Path(source['source'])


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


assert digest(original) == source['source_sha256']
gap = b'<c r="K24" s="365"/>'
cases = [
    ('empty-gap', 'xl/worksheets/sheet5.xml', gap, gap, True),
    ('absent-gap', 'xl/worksheets/sheet5.xml', gap, b'', True),
    ('gap-value', 'xl/worksheets/sheet5.xml', gap, b'<c r="K24" s="365"><v>0</v></c>', False),
    ('gap-formula', 'xl/worksheets/sheet5.xml', gap, b'<c r="K24" s="365"><f>Print_Area</f></c>', False),
    ('gap-inline', 'xl/worksheets/sheet5.xml', gap, b'<c r="K24" s="365"><is/></c>', False),
    ('gap-attribute', 'xl/worksheets/sheet5.xml', gap, b'<c r="K24" s="365" t="n"/>', False),
    ('gap-duplicate', 'xl/worksheets/sheet5.xml', gap, gap + gap, False),
    ('gap-negative-style', 'xl/worksheets/sheet5.xml', gap, b'<c r="K24" s="-1"/>', False),
    ('gap-huge-style', 'xl/worksheets/sheet5.xml', gap, b'<c r="K24" s="4294967296"/>', False),
    ('error-name-suffix', 'xl/worksheets/sheet8.xml', b'SUM(#REF!)', b'SUM(#REF!Name)', False),
    ('dynamic-expression', 'xl/worksheets/sheet8.xml', b'SUM(#REF!)', b'INDIRECT("A1")', False),
    ('external-expression', 'xl/worksheets/sheet8.xml', b'SUM(#REF!)', b'SUM([1]Sheet1!A1)', False),
]
records = []
with zipfile.ZipFile(original) as archive:
    for label, part, before, after, expected in cases:
        assert archive.read(part).count(before) == 1, label
        destination = DESTINATION / (label + '.xlsx')
        with zipfile.ZipFile(destination, 'x') as output:
            for entry in archive.infolist():
                payload = archive.read(entry)
                if entry.filename == part:
                    payload = payload.replace(before, after)
                output.writestr(copy.copy(entry), payload)
        records.append(dict(name=label, side='fixture', source=str(destination),
                            source_sha256=digest(destination),
                            private_copy=str(DESTINATION / (label + '-prepared.xlsx')),
                            expected=expected))
assert digest(original) == source['source_sha256']
with (DESTINATION / 'inputs.json').open('x') as stream:
    json.dump(records, stream, indent=2)
script = (ROOT / 'prepare.ps1').read_text(encoding='utf-8-sig')
old = "$root = '" + str(ROOT) + "'"
assert old in script
script = script.replace(old, "$root = '" + str(DESTINATION) + "'")
(DESTINATION / 'prepare.ps1').write_text(script, encoding='utf-8-sig')
print('Twelve source-bound package fixtures created; original unchanged.')
