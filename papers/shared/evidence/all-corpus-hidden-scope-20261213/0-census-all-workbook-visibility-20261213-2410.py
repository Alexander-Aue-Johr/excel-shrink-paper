"""Read visibility declarations for every corpus workbook, without coverage credit.

Only workbook.xml and its relationships are read. File metadata and ZIP CRCs
protect the read, but this census does not rehash entire input workbooks. Any
selected follow-up must verify those expected source identities separately.
"""

from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import zipfile

import psutil

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/all-workbook-visibility-census-20261213-2410')
MATRIX = Path('I:/deltasieve-work/post-icde2027/coverage-ledgers/coverage-matrix-snowshoe-20261213-r195.jsonl.gz')
MATRIX_SHA256 = 'ef41641dec9f647ef311a3c6c5265a53c7d436525dc8304310c45919f8f24d89'
MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PACKAGE_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fingerprint(path):
    stat = path.stat()
    return dict(device=stat.st_dev, inode=stat.st_ino, bytes=stat.st_size,
                mtime_ns=stat.st_mtime_ns)


def read_visibility(path):
    before = fingerprint(path)
    parts = {}
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist()) > 100000:
            raise ValueError('Package entry budget exceeded')
        for name, tag in [('xl/workbook.xml', '{' + MAIN + '}workbook'),
                          ('xl/_rels/workbook.xml.rels', '{' + PACKAGE_REL + '}Relationships')]:
            matches = [info for info in archive.infolist() if info.filename == name]
            if len(matches) != 1 or matches[0].file_size > 8 * 2**20:
                raise ValueError('Missing, duplicate or oversized catalogue part: ' + name)
            data = archive.read(matches[0])
            if b'\x00' in data or b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
                raise ValueError('Unsupported encoding or DTD in catalogue')
            root = ET.fromstring(data)
            if root.tag != tag:
                raise ValueError('Unknown catalogue root: ' + name)
            parts[name] = dict(root=root, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
    workbook = parts['xl/workbook.xml']['root']
    relations = parts['xl/_rels/workbook.xml.rels']['root']
    tabs = []
    for index, node in enumerate(workbook.findall('{' + MAIN + '}sheets/{' + MAIN + '}sheet'), 1):
        relationship_id = node.get('{' + REL + '}id')
        bindings = [item for item in relations if item.get('Id') == relationship_id]
        kind = 'unresolved'
        target = None
        if len(bindings) == 1:
            relationship = bindings[0]
            kind = relationship.get('Type', '').rsplit('/', 1)[-1]
            target = relationship.get('Target')
        tabs.append(dict(index=index, name=node.get('name'), state=node.get('state', 'visible'),
                         relationship_id=relationship_id, kind=kind, target=target))
    after = fingerprint(path)
    if before != after:
        raise ValueError('Input file changed during catalogue read')
    return dict(status='catalogue_read_only_inspected', fingerprint=before, tabs=tabs,
                parts={name: {key: value for key, value in item.items() if key != 'root'}
                       for name, item in parts.items()}, full_input_sha256_verified=False)


def publish_state(value):
    temporary = ROOT / 'state.next'
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(ROOT / 'state.json')


def main():
    process = psutil.Process()
    process.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    process.ionice(psutil.IOPRIO_VERYLOW)
    output = ROOT / 'catalogues.jsonl.gz'
    proof_path = ROOT / 'proof.json'
    assert ROOT.is_dir() and not output.exists() and not proof_path.exists()
    assert digest(MATRIX) == MATRIX_SHA256
    counts = Counter()
    state_counts = Counter()
    missing_state_examples = []
    errors = []
    started = time.time()
    with gzip.open(MATRIX, 'rt', encoding='utf-8') as incoming, gzip.open(output, 'xt', encoding='utf-8') as outgoing:
        for line in incoming:
            row = json.loads(line)
            record = dict(corpus=row['corpus'], name=row['name'],
                          workbook_status=row['sheetshrink_validation_status'], sides={})
            for side in ['original', 'sheetshrink']:
                if not row.get(side):
                    record['sides'][side] = dict(status='no_input_path')
                    counts[side + ':no_input_path'] += 1
                    continue
                path = Path(row[side])
                try:
                    result = read_visibility(path)
                except (OSError, ValueError, zipfile.BadZipFile, ET.ParseError, RuntimeError) as error:
                    result = dict(status='catalogue_read_failed', error_type=type(error).__name__, error=str(error))
                    errors.append(dict(corpus=row['corpus'], name=row['name'], side=side, **result))
                result.update(source=str(path), expected_source_sha256=row.get(side + '_sha256'))
                record['sides'][side] = result
                counts[side + ':' + result['status']] += 1
                if side == 'original' and result['status'] == 'catalogue_read_only_inspected':
                    known = {(sheet.get('index'), sheet.get('name')): sheet for sheet in row.get('worksheets', [])}
                    by_name = {}
                    for sheet in row.get('worksheets', []):
                        by_name.setdefault(sheet.get('name'), []).append(sheet)
                    for tab in result['tabs']:
                        state_counts[(row['corpus'], tab['kind'], tab['state'])] += 1
                        if tab['state'] in {'hidden', 'veryHidden'}:
                            prior = known.get((tab['index'], tab['name']), {})
                            if not prior and len(by_name.get(tab['name'], [])) == 1:
                                prior = by_name[tab['name']][0]
                            if prior.get('state') != tab['state']:
                                counts['hidden_state_not_in_matrix'] += 1
                                if len(missing_state_examples) < 20:
                                    missing_state_examples.append(dict(corpus=row['corpus'], name=row['name'],
                                                                      tab=tab, matrix_state=prior.get('state')))
            outgoing.write(json.dumps(record) + '\n')
            counts['workbooks'] += 1
            if counts['workbooks'] % 100 == 0:
                publish_state(dict(status='running', at=time.time(), started=started, counts=dict(counts)))
    assert counts['workbooks'] == 40600
    assert digest(MATRIX) == MATRIX_SHA256
    proof = dict(at=time.time(), status='all_catalogues_censused_with_explicit_errors',
                 matrix=str(MATRIX), matrix_sha256=MATRIX_SHA256,
                 output=str(output), output_sha256=digest(output), counts=dict(counts), errors=errors,
                 visibility_groups=[dict(corpus=key[0], kind=key[1], state=key[2], count=value)
                                    for key, value in sorted(state_counts.items())],
                 missing_state_examples=missing_state_examples, elapsed_seconds=time.time() - started,
                 source_sha256=digest(__file__), coverage_credit=False,
                 scope='Visibility catalogue census only. Entire input SHA values are expected identities, not reverified here. No hidden-view waiver, rendered equality, producer changes or researcher review.')
    with proof_path.open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, indent=2)
    publish_state(dict(status='completed_pending_scope_audit', at=time.time(), counts=dict(counts), proof_sha256=digest(proof_path)))
    print(json.dumps(dict(counts=dict(counts), elapsed_seconds=proof['elapsed_seconds'])))


if __name__ == '__main__':
    main()
