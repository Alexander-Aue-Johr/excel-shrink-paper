"""Rebind existing empty native properties without inventing image comparisons."""
import gzip
import importlib.util
import json
from pathlib import Path
import time

from exact_zip_payload_source_binding_v1 import checked_file, verify_payload_binding
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/unresolved-native-properties-20261213-2501')
SCOPE = Path('I:/deltasieve-work/post-icde2027/hidden-scope-reconciliation-20261213-2493/hidden-contexts.jsonl.gz')
MATRIX = Path('I:/deltasieve-work/post-icde2027/coverage-ledgers/coverage-matrix-snowshoe-20261213-r195.jsonl.gz')


def main():
    specification = importlib.util.spec_from_file_location('existing_empty_scope', BASE / 'audit-hidden-view-scope-20261213-2429.py')
    existing = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(existing)
    with gzip.open(SCOPE, 'rt', encoding='utf-8') as stream:
        contexts = [row for row in map(json.loads, stream)
                    if row['category'] == 'unresolved_tab_binding_requires_audit']
    assert len(contexts) == 175
    keys = {(row['corpus'], row['name']) for row in contexts}
    rows = {}
    with gzip.open(MATRIX, 'rt', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if (row['corpus'], row['name']) in keys:
                rows[row['corpus'], row['name']] = row
    pairs, originals, results = {}, {}, []
    for context in contexts:
        try:
            row = rows[context['corpus'], context['name']]
            evidence = row.get('native_declaration_evidence', {})
            assert evidence.get('status') == 'paired_native_empty_veryhidden_officejs_properties_verified', 'No supported prior property evidence'
            assert evidence['original_sha256'] == context['original_sha256']
            metadata_row = dict(row, sheetshrink_sha256=evidence['candidate_sha256'])
            assert existing.verified_properties_declaration(
                metadata_row, dict(name=context['worksheet'], index=context['index'])), 'Existing property invariants rejected'
            receipt_path = Path(evidence['receipt'])
            assert digest(receipt_path) == evidence['receipt_sha256']
            receipt = json.loads(receipt_path.read_bytes())
            assert receipt['original_sha256'] == context['original_sha256']
            assert receipt['sheetshrink_sha256'] == evidence['candidate_sha256']
            for field in ('native', 'retention'):
                assert receipt[field]['returncode'] == 0
                assert receipt[field]['job_counters']['active_processes'] == 0
            original_key = context['original'], context['original_sha256']
            if original_key not in originals:
                checked_file(*original_key)
                originals[original_key] = True
            pair_key = (receipt['sheetshrink'], evidence['candidate_sha256'],
                        context['candidate'], context['candidate_sha256'])
            if pair_key not in pairs:
                pairs[pair_key] = verify_payload_binding(*pair_key)
            result = dict(context=context, status='existing_native_empty_properties_rebound_to_current_inputs',
                          source_audit=evidence['source_audit'], source_audit_sha256=evidence['source_audit_sha256'],
                          receipt=str(receipt_path), receipt_sha256=evidence['receipt_sha256'],
                          observed_metadata_candidate_sha256=evidence['candidate_sha256'],
                          current_candidate_sha256=context['candidate_sha256'], payload_binding=pairs[pair_key],
                          metadata_identity_adapter='Only metadata audit uses observed candidate identity; current raw source record remains unchanged.',
                          new_native_runs=0, paired_pixels=False, full_rebuild_proven_by_this_record=False,
                          new_review_status_assigned=False, primary_workbook_credit=False)
        except (OSError, ValueError, AssertionError, KeyError) as error:
            result = dict(context=context, status='pending_source_or_native_property_binding',
                          error=repr(error), primary_workbook_credit=False)
        results.append(result)
    ROOT.mkdir()
    output = ROOT / 'contexts.jsonl.gz'
    with gzip.open(output, 'wt', encoding='utf-8') as stream:
        for row in results:
            stream.write(json.dumps(row, ensure_ascii=True) + '\n')
    passed = sum(row['status'] == 'existing_native_empty_properties_rebound_to_current_inputs' for row in results)
    proof = dict(at=time.time(), contexts=len(results), input_bound_properties=passed, pending=len(results)-passed,
                 output_sha256=digest(output), new_native_runs=0, paired_pixels=False,
                 full_rebuild_proven_by_this_record=False, primary_workbook_credit=False,
                 bindings={str(path): digest(path) for path in (Path(__file__), SCOPE, MATRIX,
                           BASE / 'audit-hidden-view-scope-20261213-2429.py',
                           BASE / 'exact_zip_payload_source_binding_v1.py',
                           BASE / 'exact-payload-source-controls-20261213-2500.json')},
                 scope='Existing complete veryHidden/position/format-inclusive null UsedRange/zero-shapes-and-charts properties only. All ZIP payloads rebound exactly; no new render or formula-result proof.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({key: proof[key] for key in ('contexts', 'input_bound_properties', 'pending')}))


if __name__ == '__main__':
    main()
