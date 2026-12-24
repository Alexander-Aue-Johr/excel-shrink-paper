"""Independently preserve every non-admission field and recheck both native lanes."""
from collections import Counter
import gzip
import json
from pathlib import Path
import time

from producer_revision_evidence import digest

BASE = Path(__file__).parent
PROOF = Path('G:/deltasieve-work/post-icde2027/current9-empty-properties-20261216-4112/proof.json')
OUTPUT = BASE / 'current9-empty-properties-independent-preservation-20261216-4113.json'


def main():
    assert not OUTPUT.exists()
    proof = json.loads(PROOF.read_bytes())
    assert digest(proof['source']) == proof['source_sha256']
    assert digest(proof['output']) == proof['output_sha256']
    assert all(digest(path) == sha for path, sha in proof['bindings'].items())
    counts = Counter()
    changed = unchanged = 0
    allowed = {'category', 'previous_category', 'native_declaration_evidence', 'coverage_credit', 'full_input_sha256_verified_by_context_qualification', 'scope'}
    with gzip.open(proof['source'], 'rt', encoding='utf-8') as old, gzip.open(proof['output'], 'rt', encoding='utf-8') as new:
        for before_line, after_line in zip(old, new, strict=True):
            before, after = json.loads(before_line), json.loads(after_line)
            counts[after['category']] += 1
            if before == after:
                unchanged += 1
                continue
            assert before['kind'] == 'unresolved' and before['stored_visibility'] == 'veryHidden'
            assert before['category'] == 'current_producer_explicit_context_required'
            assert after['category'] == 'source_bound_existing_native_empty_properties'
            evidence = after['native_declaration_evidence']
            assert evidence['original_sha256'] == before['original_sha256'] and evidence['candidate_sha256'] == before['candidate_sha256']
            for key in ('source_audit', 'receipt', 'source_qualification'):
                assert digest(evidence[key]) == evidence[key + '_sha256']
            qualification = json.loads(Path(evidence['source_qualification']).read_bytes())
            raw = qualification['raw_record']
            assert raw['original_sha256'] == before['original_sha256'] and raw['candidate_sha256'] == before['candidate_sha256']
            receipt = json.loads(Path(evidence['receipt']).read_bytes())
            assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
            report = json.loads(Path(evidence['source_audit']).read_bytes())
            for lane in ('O', 'SD'):
                inventory = report['native_worksheet_inventories'][lane]['inventory']
                assert inventory['complete'] is True and inventory['collection'] == 'Excel.Workbook.worksheets'
                matches = [i for i in inventory['items'] if i['name'] == before['worksheet']]
                assert len(matches) == 1
                item = matches[0]
                assert item['position'] + 1 == before['index'] and item['visibility'] == 'VeryHidden'
                assert item['used_range'] == {'address': None, 'includes_formatting': True, 'is_null': True}
                assert item['drawing_objects'] == {'charts': 0, 'shapes': 0}
            assert after['coverage_credit'] is True and after['full_input_sha256_verified_by_context_qualification'] is True
            assert after['previous_category'] == before['category']
            restored = dict(after)
            for field in allowed:
                if field in before:
                    restored[field] = before[field]
                else:
                    restored.pop(field, None)
            assert restored == before
            changed += 1
    assert changed == 9 and unchanged == 9779 and dict(counts) == proof['categories']
    OUTPUT.write_text(json.dumps(dict(at=time.time(), status='all9788_rows_verified_nine_exact_native_property_dispositions', changed_contexts=changed, unchanged_contexts=unchanged,
                                     ledger=proof['output'], ledger_sha256=proof['output_sha256'], admission_sha256=digest(PROOF), script_sha256=digest(__file__),
                                     scope='All other context rows and unrelated fields preserved, including48 current visible chart exports and95 hidden views. No paired pixel or researcher review inferred.'), indent=2), encoding='utf-8')
    print('Nine exact native property dispositions verified;9779 other rows unchanged.')


if __name__ == '__main__':
    main()
