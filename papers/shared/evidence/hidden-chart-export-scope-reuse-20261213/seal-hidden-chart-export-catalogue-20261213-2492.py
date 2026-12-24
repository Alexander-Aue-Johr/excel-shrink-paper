"""Seal reused chart-export scope while preserving existing pixel findings/reviews."""
import gzip
import json
from pathlib import Path
import time

from worksheet_view_package_evidence_v1 import digest

ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-chart-export-catalogue-20261213-2492')
INPUT_ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-chart-input-bindings-20261213-2491')
EXPORT_ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-chart-export-candidates-20261213-2487')
MATRIX = Path('I:/deltasieve-work/post-icde2027/coverage-ledgers/coverage-matrix-snowshoe-20261213-r195.jsonl.gz')


def main():
    input_proof_path = INPUT_ROOT / 'proof.json'
    export_proof_path = EXPORT_ROOT / 'proof.json'
    input_proof = json.loads(input_proof_path.read_bytes())
    export_proof = json.loads(export_proof_path.read_bytes())
    assert input_proof['contexts'] == input_proof['input_bound'] == 141
    assert input_proof['pending'] == 0
    assert digest(MATRIX) == export_proof['matrix_sha256']
    assert digest(INPUT_ROOT / 'contexts.jsonl.gz') == input_proof['results_sha256']
    assert digest(EXPORT_ROOT / 'contexts.jsonl.gz') == input_proof['candidates_sha256']
    for name, binding in input_proof['checked_files'].items():
        assert digest(Path(name)) == binding['sha256']
    with gzip.open(INPUT_ROOT / 'contexts.jsonl.gz', 'rt', encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream]
    images, entries = {}, []
    for row in rows:
        context = row['context']
        assert row['input_bound_export_witnesses'] and not row['errors']
        exports = []
        for witness in row['input_bound_export_witnesses']:
            export = witness['export']
            assert digest(Path(witness['receipt'])) == witness['receipt_sha256']
            for image in export['images']:
                path = Path(image['path'])
                if str(path) not in images:
                    images[str(path)] = digest(path)
                assert images[str(path)] == image['file_sha256']
            exports.append(dict(report=export['report'], report_sha256=export['report_sha256'],
                                native_candidate_sha256=export['native_candidate_sha256'],
                                receipt=witness['receipt'], receipt_sha256=witness['receipt_sha256'],
                                chart=export['chart'], pixels_differ=export['pixels_differ'],
                                decoded_pair_equal=export['decoded_pair_equal'], images=export['images']))
        entries.append(dict(corpus=context['corpus'], name=context['name'],
                            worksheet=context['worksheet'], index=context['index'],
                            stored_visibility=context['stored_visibility'],
                            original_sha256=context['original_sha256'], candidate_sha256=context['candidate_sha256'],
                            status='existing_native_chart_export_rebound_to_current_inputs', exports=exports,
                            new_native_runs=0, new_review_status_assigned=False,
                            primary_workbook_credit=False,
                            observation_scope='Recorded full native chart-sheet image, not worksheet-grid or all visibility combinations.'))
    assert len(entries) == len({(row['corpus'], row['name'], row['worksheet'], row['index']) for row in entries}) == 141
    ROOT.mkdir()
    catalogue = ROOT / 'contexts.jsonl.gz'
    with gzip.open(catalogue, 'wt', encoding='utf-8') as stream:
        for entry in entries:
            stream.write(json.dumps(entry, ensure_ascii=True) + '\n')
    proof = dict(at=time.time(), status='sealed_current_input_bound_chart_export_scope',
                 contexts=len(entries), workbooks=len({(row['corpus'], row['name']) for row in entries}),
                 existing_contexts_with_pixel_findings=sum(any(export['pixels_differ'] for export in row['exports'])
                                                         for row in entries),
                 catalogue=str(catalogue), catalogue_sha256=digest(catalogue),
                 bindings={str(path): digest(path) for path in (Path(__file__), input_proof_path, export_proof_path, MATRIX)},
                 verified_image_hashes=images, new_native_runs=0, new_review_status_assigned=False,
                 primary_workbook_credit=False,
                 scope='Existing qualified-primary-ledger native exports reused through exact current inputs/ZIP payloads. Existing findings and reviews are preserved, not reclassified or counted as new regressions.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({key: proof[key] for key in ('contexts', 'workbooks', 'existing_contexts_with_pixel_findings', 'new_native_runs')}))


if __name__ == '__main__':
    main()
