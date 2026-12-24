"""Overlay independently bound view catalogues without changing prior evidence."""
from collections import Counter
import gzip
import json
from pathlib import Path
import time

from worksheet_view_package_evidence_v1 import digest

ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-scope-reconciliation-20261213-2493')
OLD = Path('I:/deltasieve-work/post-icde2027/hidden-view-scope-reconciliation-20261213-2429')
GROUPS = Path('I:/deltasieve-work/post-icde2027/grouped-corpus-context-catalogue-20261213-2488')
CHARTS = Path('I:/deltasieve-work/post-icde2027/hidden-chart-export-catalogue-20261213-2492')
IDENTITY = Path('I:/deltasieve-work/post-icde2027/hidden-identity-inputs-20261213-2432/proof.json')


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return [json.loads(line) for line in stream]


def context_key(row):
    return row['corpus'], row['name'], row['worksheet'], row['index']


def main():
    original_rows = rows(OLD / 'hidden-contexts.jsonl.gz')
    group_proof = json.loads((GROUPS / 'proof.json').read_bytes())
    chart_proof = json.loads((CHARTS / 'proof.json').read_bytes())
    assert digest(GROUPS / 'contexts.jsonl.gz') == group_proof['catalogue_sha256']
    assert digest(CHARTS / 'contexts.jsonl.gz') == chart_proof['catalogue_sha256']
    grouped = {}
    for group in rows(GROUPS / 'contexts.jsonl.gz'):
        for target in group['targets']:
            key = group['corpus'], group['name'], target['name'], target['index']
            assert key not in grouped
            grouped[key] = group, target
    charts = {context_key(row): row for row in rows(CHARTS / 'contexts.jsonl.gz')}
    identity = json.loads(IDENTITY.read_bytes())
    assert identity['source_scope_sha256'] == digest(OLD / 'proof.json')
    identity_contexts = {(row['corpus'], row['name'], row['worksheet'], row['kind'], row['stored_visibility'])
                         for row in identity['contexts']}
    identity_books = {(row['corpus'], row['name']): row for row in identity['workbooks']}
    matched = Counter()
    output = []
    for original in original_rows:
        row = dict(original)
        key = context_key(row) if 'index' in row and 'worksheet' in row else None
        if key in grouped:
            group, target = grouped[key]
            assert row['category'] == 'additional_explicit_worksheet_view_required'
            assert row['stored_visibility'] == target['stored_visibility']
            assert row['original_sha256'] == group['original_sha256']
            assert row['candidate_sha256'] == group['candidate_sha256']
            row.update(previous_category=row['category'], category='source_qualified_grouped_worksheet_view',
                       group_request_sha256=group['request_sha256'], qualification_sha256=group['qualification_sha256'])
            matched['groups'] += 1
        elif key in charts:
            chart = charts[key]
            assert row['category'] == 'native_hidden_chartsheet_coverage_requires_audit'
            assert row['stored_visibility'] == chart['stored_visibility']
            assert row['original_sha256'] == chart['original_sha256']
            assert row['candidate_sha256'] == chart['candidate_sha256']
            row.update(previous_category=row['category'], category='source_bound_native_chart_export_observation',
                       new_native_runs=0, new_review_status_assigned=False)
            matched['charts'] += 1
        elif row.get('category') == 'raw_input_identity_evidence_candidate':
            identity_key = (row['corpus'], row['name'], row['worksheet'], row['kind'], row['stored_visibility'])
            assert identity_key in identity_contexts
            book = identity_books[row['corpus'], row['name']]
            assert row['original_sha256'] == book['sides']['original']['sha256']
            assert row['candidate_sha256'] == book['sides']['candidate']['sha256'] == row['original_sha256']
            row.update(previous_category=row['category'], category='whole_input_identity_source_bound_no_extra_render',
                       new_native_runs=0, paired_pixels=False)
            matched['identity'] += 1
        output.append(row)
    assert matched == {'groups': 14, 'charts': 141, 'identity': 422}
    counts = Counter(row['category'] for row in output)
    assert counts['additional_explicit_worksheet_view_required'] == 7134
    ROOT.mkdir()
    path = ROOT / 'hidden-contexts.jsonl.gz'
    with gzip.open(path, 'wt', encoding='utf-8') as stream:
        for row in output:
            stream.write(json.dumps(row, ensure_ascii=True) + '\n')
    proof = dict(at=time.time(), records=len(output), category_counts=dict(counts), matched_catalogue_contexts=dict(matched),
                 output_sha256=digest(path),
                 bindings={str(path): digest(path) for path in
                           (Path(__file__), OLD / 'proof.json', OLD / 'hidden-contexts.jsonl.gz',
                            GROUPS / 'proof.json', CHARTS / 'proof.json', IDENTITY)},
                 primary_workbook_credit=False, new_review_status_assigned=False,
                 scope='Supplemental hidden-view scope only. Original evidence retained; byte identity, selected paired captures, unselected views and chart exports stay distinct.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({'matched': dict(matched), 'remaining_ordinary_views': counts['additional_explicit_worksheet_view_required']}))


if __name__ == '__main__':
    main()
