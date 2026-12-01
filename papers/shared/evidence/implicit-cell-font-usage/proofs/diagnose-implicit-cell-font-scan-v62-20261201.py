"""Describe the two real inputs rejected by the font-reference prepass."""
import gzip
import hashlib
import json
import re
import time
import zipfile
from pathlib import Path

base = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
selected = []
with gzip.open(base / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt') as stream:
    for row in map(json.loads, stream):
        if row['name'] == 'cstove-spectra_53efde5d31e4.xlsx' or row['name'].endswith('de117b18eb1a.xlsx'):
            selected.append(row)
assert len(selected) == 2
proof = dict(created=time.time(), files=[], scope='XML serialization diagnosis only; not a native visual-equivalence claim.')
for row in selected:
    with Path(row['original']).open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == row['original_sha256']
    sheets = []
    with zipfile.ZipFile(row['original']) as archive:
        for name in archive.namelist():
            if not name.startswith('xl/worksheets/') or not name.endswith('.xml'):
                continue
            data = archive.read(name)
            counts = dict(cells=0, implicit_coordinate=0, explicit_style=0, implicit_coordinate_with_explicit_style=0)
            examples = []
            for match in re.finditer(rb'<c(?=[\s/>])[^>]*>', data):
                tag = match.group()
                coordinate = re.search(rb'\sr\s*=', tag) is not None
                style = re.search(rb'\ss\s*=', tag) is not None
                counts['cells'] += 1
                counts['implicit_coordinate'] += not coordinate
                counts['explicit_style'] += style
                counts['implicit_coordinate_with_explicit_style'] += not coordinate and style
                if not coordinate and len(examples) < 3:
                    examples.append(tag.decode('ascii'))
            sheets.append(dict(part=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), counts=counts, implicit_examples=examples))
    proof['files'].append(dict(name=row['name'], original=row['original'], original_sha256=row['original_sha256'], worksheets=sheets))
(base / 'implicit-cell-font-scan-v62-input-diagnosis-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof, indent=2))
