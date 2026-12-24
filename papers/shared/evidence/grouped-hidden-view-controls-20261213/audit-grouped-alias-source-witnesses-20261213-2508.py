"""Extend witness data for new source identities; keep every alias rule unchanged."""
import json
import hashlib
from pathlib import Path
import time
import zipfile

from inactive_cache_alias_native_evidence_v18 import (
    RESOURCE_LIMITS, verify_prepared_footprint, verify_no_alias_companion,
)
from large_worksheet_cache_alias_source_v2 import inspect
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/grouped-alias-source-witnesses-20261213-2507')


def main():
    receipt = json.loads((ROOT / 'alias-preparation.receipt.json').read_bytes())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    prepared = json.loads((ROOT / 'preparations.json').read_text(encoding='utf-8-sig'))
    assert len(prepared) == 4
    parent_path = BASE / 'theme-family-hardened-source-witnesses-20261213-2120.json'
    parent = json.loads(parent_path.read_bytes())
    audit = dict(parent, records=list(parent['records']), no_alias_records=list(parent['no_alias_records']),
                 bindings=dict(parent['bindings']))
    sources = {}
    for row in prepared:
        evidence = row['native_alias_evidence']
        assert digest(Path(row['source'])) == row['source_sha256']
        assert digest(Path(row['prepared'])) == row['prepared_sha256']
        if evidence['version'] not in (5, 6):
            continue
        assert evidence['version'] in (5, 6) and evidence['inspection_limits'] == RESOURCE_LIMITS
        independent = inspect(row['source'], row['source_sha256'])
        witness = dict(name=row['id'], side='original' if row['lane'] == 'O' else 'candidate',
                       source=row['source'], prepared=row['prepared'],
                       source_sha256=row['source_sha256'], prepared_sha256=row['prepared_sha256'],
                       changed_parts=['xl/workbook.xml'], native_alias_evidence=evidence,
                       source_audit=independent, inspection_domain=RESOURCE_LIMITS['policy'])
        assert evidence['source_sha256'] == row['source_sha256']
        assert evidence['prepared_sha256'] == row['prepared_sha256']
        verify_prepared_footprint(witness, evidence)
        audit['records'].append(witness)
        if row['lane'] == 'O':
            sources[row['id']] = row['source_sha256']
    for row in prepared:
        if row['native_alias_evidence']['version'] != 1:
            continue
        assert row['lane'] == 'SD'
        with zipfile.ZipFile(row['source']) as package:
            assert package.getinfo('xl/workbook.xml').file_size <= 8 * 1024**2
            workbook_xml = package.read('xl/workbook.xml')
        witness = dict(name=row['id'], side='candidate', source=row['source'],
                       source_sha256=row['source_sha256'], native_alias_evidence=row['native_alias_evidence'],
                       companion_original_sha256=sources[row['id']],
                       no_edit_verified=row['source_sha256'] == row['prepared_sha256'],
                       prepared=row['prepared'], prepared_sha256=row['prepared_sha256'],
                       workbook_xml_sha256=hashlib.sha256(workbook_xml).hexdigest(),
                       inspected_workbook_bytes=len(workbook_xml))
        record = dict(original_sha256=sources[row['id']], candidate_sha256=row['source_sha256'])
        report = dict(capture_preparation={'SD': {'unused_print_alias_preparation': row['native_alias_evidence']}})
        verify_no_alias_companion(witness, record, report)
        audit['no_alias_records'].append(witness)
    assert len({row['source_sha256'] for row in audit['records']}) == len(audit['records'])
    assert len({row['source_sha256'] for row in audit['no_alias_records']}) == len(audit['no_alias_records'])
    for path in (Path(__file__), parent_path, ROOT / 'inputs.json', ROOT / 'helper.json', ROOT / 'prepare.ps1',
                 ROOT / 'preparations.json', ROOT / 'alias-preparation.receipt.json'):
        audit['bindings'][str(path)] = digest(path)
    audit.update(at=time.time(), scope='Existing alias grammar unchanged; exact grouped opening identities add three independently inspected alias sources and one no-alias companion.')
    destination = BASE / 'grouped-alias-source-witnesses-20261213-2508.json'
    with destination.open('x', encoding='utf-8') as stream:
        json.dump(audit, stream, indent=2)
    print(json.dumps({'new_alias_sources': 3, 'new_no_alias_companions': 1, 'audit_sha256': digest(destination)}))


if __name__ == '__main__':
    main()
