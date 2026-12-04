"""Correct only declaration method labels, retaining every scientific observation."""
import collections
import copy
import gzip
import json
import time
from pathlib import Path
from native_direct_declaration_coverage import DECLARATION_METHODS, declaration_issue_unresolved
from producer_revision_evidence import digest

BASE = Path(__file__).parent
SOURCE = BASE / 'coverage-matrix-empty-tail-height-1232-20261204-r15.jsonl.gz'
OUTPUT = BASE / 'coverage-matrix-empty-tail-height-1232-20261204-r17.jsonl.gz'


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        yield from map(json.loads, stream)


def main():
    assert not OUTPUT.exists()
    tests_path = BASE / 'declaration-method-replay-tests-1577-20261204.json'
    tests = json.loads(tests_path.read_bytes())
    assert tests['tests'] == 5
    assert tests['source_sha256'] == digest(BASE / 'build-producer-revision-coverage-empty-tail-1576-20261204.py')
    changes = []
    counts = collections.Counter()
    qualified_records = 0
    audit_bindings = {}
    checked_receipts = 0
    pending = OUTPUT.with_suffix('.partial')
    assert not pending.exists()
    with gzip.open(pending, 'xt', encoding='utf-8') as stream:
        total = 0
        for row in rows(SOURCE):
            total += 1
            before = copy.deepcopy(row)
            record = row.get('native_declaration_evidence')
            issues = [sheet for sheet in row.get('worksheets', []) if sheet.get('issue')]
            if record and issues and all(not declaration_issue_unresolved(sheet, row) for sheet in issues):
                assert record['status'] in DECLARATION_METHODS
                assert {s['name'] for s in issues} == set(record['declaration_names'])
                audit_path = record['source_audit']
                if audit_path not in audit_bindings:
                    audit_bindings[audit_path] = digest(audit_path)
                assert audit_bindings[audit_path] == record['source_audit_sha256']
                if 'receipt' in record:
                    assert digest(record['receipt']) == record['receipt_sha256']
                    checked_receipts += 1
                qualified_records += 1
                expected = DECLARATION_METHODS[record['status']][1]
                for sheet in issues:
                    sheet['validation_status'] = expected
            if row != before:
                assert {k for k in set(row) | set(before) if row.get(k) != before.get(k)} == {'worksheets'}
                for old_sheet, new_sheet in zip(before['worksheets'], row['worksheets'], strict=True):
                    changed = {k for k in set(old_sheet) | set(new_sheet) if old_sheet.get(k) != new_sheet.get(k)}
                    assert not changed or changed == {'validation_status'}
                row['validation_update_history'] = [*row.get('validation_update_history', []), before]
                changes.append(dict(corpus=row['corpus'], name=row['name'], method=record['status']))
            counts[row['sheetshrink_validation_status']] += 1
            stream.write(json.dumps(row) + '\n')
    assert total == 40600
    assert all(digest(path) == identity for path, identity in audit_bindings.items())
    pending.rename(OUTPUT)
    changed_keys = {(r['corpus'], r['name']) for r in changes}
    audited = 0
    for before, after in zip(rows(SOURCE), rows(OUTPUT), strict=True):
        assert (before['corpus'], before['name']) == (after['corpus'], after['name'])
        if (before['corpus'], before['name']) in changed_keys:
            assert after['validation_update_history'][-1] == before
            assert after['sheetshrink_validation_status'] == before['sheetshrink_validation_status']
            assert after.get('evidence_candidates') == before.get('evidence_candidates')
        else:
            assert before == after
        audited += 1
    assert audited == total
    proof = dict(at=time.time(), status='native_declaration_method_labels_corrected_scientific_evidence_unchanged', source_sha256=digest(SOURCE), output_sha256=digest(OUTPUT), audited_rows=audited, qualified_declaration_records_checked=qualified_records, directly_bound_receipts_checked=checked_receipts, source_audit_bindings=audit_bindings, changes=changes, counts=dict(counts), tests_sha256=digest(tests_path), declaration_helper_sha256=digest(BASE / 'native_direct_declaration_coverage.py'), scope='Worksheet method labels only; source audits rechecked, including per-case receipts where the existing record has that field. Historical aggregate-audit records retain their original scope; no new per-case receipt is invented. Whole former rows retained. No new native execution, success count, pixel comparison, cleared finding or researcher review. Future observation replay must use version1576 rather than the historical hardcoded method label.')
    output = BASE / 'declaration-method-label-correction-proof-1581-20261204.json'
    assert not output.exists()
    output.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(dict(status=proof['status'], changed_rows=len(changes), checked_records=qualified_records, audited_rows=audited)))


if __name__ == '__main__':
    main()
