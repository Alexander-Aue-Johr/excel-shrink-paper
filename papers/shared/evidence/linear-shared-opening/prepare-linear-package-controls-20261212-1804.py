"""Create bounded private package fixtures without modifying corpus sources."""

import copy
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('I:/deltasieve-work/post-icde2027/linear-shared-prototype-20261212-1801')
DESTINATION = ROOT / 'package-controls-1804'
DESTINATION.mkdir()
source = json.loads((ROOT / 'inputs.json').read_bytes())[0]
original = Path(source['source'])


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


assert digest(original) == source['source_sha256']
with zipfile.ZipFile(original) as archive:
    sheet = archive.read('xl/worksheets/sheet11.xml')
    formula = b'<f t="shared" ref="D60:K60" si="0">D37+D59</f>'
    assert sheet.count(formula) == 1
    cases = [
        ('complete-row', formula, True),
        ('local-master', formula.replace(b'D37+D59', b'D37+D59+1'), True),
        ('missing-follower', formula.replace(b'ref="D60:K60"', b'ref="D60:L60"'), False),
        ('extra-follower', formula.replace(b'ref="D60:K60"', b'ref="D60:J60"'), False),
        ('two-dimensional', formula.replace(b'ref="D60:K60"', b'ref="D60:E63"'), False),
        ('reversed', formula.replace(b'ref="D60:K60"', b'ref="K60:D60"'), False),
        ('unknown-attribute', formula.replace(b'<f ', b'<f ca="1" '), False),
        ('negative-id', formula.replace(b'si="0"', b'si="-1"'), False),
        ('external-expression', formula.replace(b'D37+D59', b'[1]Sheet1!D37'), False),
        ('indirect-expression', formula.replace(b'D37+D59', b'INDIRECT("D37")'), False),
        ('missing-range', formula.replace(b' ref="D60:K60"', b''), False),
    ]
    records = []
    for label, replacement, expected in cases:
        destination = DESTINATION / (label + '.xlsx')
        with zipfile.ZipFile(destination, 'x') as output:
            for entry in archive.infolist():
                payload = archive.read(entry)
                if entry.filename == 'xl/worksheets/sheet11.xml':
                    payload = payload.replace(formula, replacement)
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
print('Eleven source-bound package fixtures created; original unchanged.')
