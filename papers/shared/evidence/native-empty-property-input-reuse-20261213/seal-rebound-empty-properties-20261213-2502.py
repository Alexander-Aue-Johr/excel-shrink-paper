"""Seal pre-save property observations, explicitly without paired pixels."""
import gzip
import json
from pathlib import Path
import time

from exact_zip_payload_source_binding_v1 import checked_file
from worksheet_view_package_evidence_v1 import digest

ROOT = Path('I:/deltasieve-work/post-icde2027/rebound-empty-properties-catalogue-20261213-2502')
INPUT = Path('I:/deltasieve-work/post-icde2027/unresolved-native-properties-20261213-2501')


def main():
    proof_path = INPUT / 'proof.json'
    source = json.loads(proof_path.read_bytes())
    assert source['input_bound_properties'] == 167 and source['pending'] == 8
    assert digest(INPUT / 'contexts.jsonl.gz') == source['output_sha256']
    assert all(digest(Path(path)) == identity for path, identity in source['bindings'].items())
    with gzip.open(INPUT / 'contexts.jsonl.gz', 'rt', encoding='utf-8') as stream:
        rows = [row for row in map(json.loads, stream)
                if row['status'] == 'existing_native_empty_properties_rebound_to_current_inputs']
    checked, entries = {}, []

    def check(value, identity):
        key = str(value), identity
        if key not in checked:
            checked_file(*key)
            checked[key] = True

    for row in rows:
        context = row['context']
        check(context['original'], context['original_sha256'])
        binding = row['payload_binding']
        check(binding['observed'], binding['observed_sha256'])
        check(binding['current'], binding['current_sha256'])
        assert binding['current_sha256'] == context['candidate_sha256']
        check(row['source_audit'], row['source_audit_sha256'])
        check(row['receipt'], row['receipt_sha256'])
        report = json.loads(Path(row['source_audit']).read_bytes())
        assert report['workbook_inventory']['original_sha256'] == context['original_sha256']
        properties = {}
        for lane in ('O', 'SD'):
            inventory = report['native_worksheet_inventories'][lane]['inventory']
            assert inventory['complete'] is True and inventory['collection'] == 'Excel.Workbook.worksheets'
            selected = [item for item in inventory['items'] if item.get('name') == context['worksheet']]
            assert len(selected) == 1
            item = selected[0]
            assert item['position'] == context['index'] - 1 and item['visibility'] == 'VeryHidden'
            assert item['used_range'] == dict(address=None, includes_formatting=True, is_null=True)
            assert item['drawing_objects'] == dict(charts=0, shapes=0)
            properties[lane] = item
        entries.append(dict(context=context, observed_properties=properties,
                            source_audit=row['source_audit'], source_audit_sha256=row['source_audit_sha256'],
                            receipt=row['receipt'], receipt_sha256=row['receipt_sha256'],
                            status='source_bound_existing_native_empty_properties', paired_pixels=False,
                            full_rebuild_proven_by_this_record=False, new_native_runs=0,
                            new_review_status_assigned=False, primary_workbook_credit=False))
    assert len(entries) == 167
    ROOT.mkdir()
    output = ROOT / 'contexts.jsonl.gz'
    with gzip.open(output, 'wt', encoding='utf-8') as stream:
        for row in entries:
            stream.write(json.dumps(row, ensure_ascii=True) + '\n')
    proof = dict(at=time.time(), status='sealed_source_bound_pre_save_properties', contexts=len(entries),
                 workbooks=len({(row['context']['corpus'], row['context']['name']) for row in entries}),
                 catalogue=str(output), catalogue_sha256=digest(output), source_proof_sha256=digest(proof_path),
                 new_native_runs=0, paired_pixels=False, full_rebuild_proven_by_this_record=False,
                 primary_workbook_credit=False,
                 scope='Existing pre-save native properties rebound through exact source payloads. Not a new render, formula execution, full rebuild of these tabs or human review.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({key: proof[key] for key in ('contexts', 'workbooks', 'paired_pixels')}))


if __name__ == '__main__':
    main()
