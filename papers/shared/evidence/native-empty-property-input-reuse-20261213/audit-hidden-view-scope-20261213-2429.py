"""Reconcile all hidden declarations with explicit views and identity evidence.

These are follow-up categories, not new validation verdicts. In particular,
catalogue identity and a missing capture do not prove rendered equality.
"""

from collections import Counter
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import time

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-view-scope-reconciliation-20261213-2429')
CENSUS = Path('I:/deltasieve-work/post-icde2027/all-workbook-visibility-census-20261213-2410/proof.json')
OLD_VIEWS = Path('I:/deltasieve-work/post-icde2027/hidden-view-coverage-final-20261212-1458/coverage.json')
OBSERVED = {
    'native_current_workflow_completed_no_differences',
    'identity_verified_native_original_rebuilt_duplicate_omitted',
    'producer_payload_reused_native_no_differences',
    'native_current_workflow_completed_with_findings',
    'producer_payload_reused_native_with_findings',
}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def context_key(row):
    return row['corpus'], row['name'], row['worksheet'], row['original_sha256'], row['candidate_sha256']


def existing_contexts():
    document = json.loads(OLD_VIEWS.read_bytes())
    assert len(document['entries']) == 174 and document['native_remaining'] == 0
    result = {}
    for row in document['entries']:
        qualification = row['source_qualification']
        assert digest(qualification['qualification']) == qualification['qualification_sha256']
        assert digest(row['report']) == row['report_sha256']
        result[context_key(row)] = row
    return result


EMPTY_REPORTS = {}
EMPTY_BINDINGS = {}


def verified_properties_declaration(row, tab):
    evidence = row.get('native_declaration_evidence', {})
    if evidence.get('status') != 'paired_native_empty_veryhidden_officejs_properties_verified':
        return False
    if evidence.get('original_sha256') != row['original_sha256'] or evidence.get('candidate_sha256') != row.get('sheetshrink_sha256'):
        return False
    if tab['name'] not in evidence.get('declaration_names', []):
        return False
    key = evidence.get('source_audit_sha256')
    if key not in EMPTY_REPORTS:
        try:
            audit = Path(evidence['source_audit'])
            receipt = Path(evidence['receipt'])
            if digest(audit) != key or digest(receipt) != evidence['receipt_sha256']:
                return False
            report = json.loads(audit.read_bytes())
            if report['workbook_inventory']['original_sha256'] != row['original_sha256']:
                return False
            EMPTY_REPORTS[key] = report
            EMPTY_BINDINGS[str(audit)] = key
            EMPTY_BINDINGS[str(receipt)] = evidence['receipt_sha256']
        except (OSError, KeyError, ValueError):
            return False
    report = EMPTY_REPORTS[key]
    for lane in ['O', 'SD']:
        inventory = report.get('native_worksheet_inventories', {}).get(lane, {}).get('inventory', {})
        if inventory.get('complete') is not True or inventory.get('collection') != 'Excel.Workbook.worksheets':
            return False
        matches = [item for item in inventory.get('items', []) if item.get('name') == tab['name']]
        if len(matches) != 1:
            return False
        item = matches[0]
        if item.get('visibility') != 'VeryHidden' or item.get('position') != tab['index'] - 1:
            return False
        if item.get('used_range') != {'address': None, 'includes_formatting': True, 'is_null': True}:
            return False
        if item.get('drawing_objects') != {'charts': 0, 'shapes': 0}:
            return False
    return True


def classify(row, tab, old, new):
    if row['sheetshrink_validation_status'] == 'no_supported_producer_output':
        return 'no_supported_sheetshrink_output'
    if row['sheetshrink_validation_status'] in OBSERVED and row['original_sha256'] == row['sheetshrink_sha256']:
        return 'raw_input_identity_evidence_candidate'
    if tab['kind'] == 'unresolved':
        if verified_properties_declaration(row, tab):
            return 'existing_native_empty_declaration_evidence'
        matching = [sheet for sheet in row.get('worksheets', []) if sheet.get('name') == tab['name']]
        if len(matching) == 1 and matching[0].get('validation_status') == 'native_empty_veryhidden_materialization_no_paired_pixels':
            return 'existing_native_empty_declaration_evidence'
        return 'unresolved_tab_binding_requires_audit'
    if tab['kind'] == 'dialogsheet':
        return 'native_dialogsheet_view_support_requires_audit'
    if tab['kind'] == 'chartsheet':
        return 'native_hidden_chartsheet_coverage_requires_audit'
    if tab['kind'] != 'worksheet':
        return 'unknown_hidden_tab_type_requires_audit'
    key = row['corpus'], row['name'], tab['name'], row['original_sha256'], row['sheetshrink_sha256']
    if key in old:
        return 'existing_source_qualified_explicit_view'
    if key in new:
        return 'new_source_qualified_explicit_view_pending_admission'
    if row['sheetshrink_validation_status'] not in OBSERVED:
        return 'pending_primary_workbook_observation'
    if row['original_sha256'] == row['sheetshrink_sha256']:
        return 'raw_input_identity_evidence_candidate'
    return 'additional_explicit_worksheet_view_required'


def main():
    ROOT.mkdir()
    census = json.loads(CENSUS.read_bytes())
    assert digest(census['matrix']) == census['matrix_sha256']
    assert digest(census['output']) == census['output_sha256']
    receipt = json.loads((CENSUS.parent / 'visibility-census.receipt.json').read_bytes())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    old = existing_contexts()
    pilot = json.loads((BASE / 'new-hidden-view-pilot-plan-20261213-2412.json').read_bytes())
    qualified_path = Path('I:/deltasieve-work/post-icde2027/new-hidden-view-full-source-qualification-20261213-2420/proof.json')
    qualified = json.loads(qualified_path.read_bytes())
    assert len(qualified['records']) == 2 and not qualified['unqualified']
    assert {row['id'] for row in qualified['records']} == {row['id'] for row in pilot['records']}
    new = {context_key(row): row for row in pilot['records']}
    counts = Counter()
    groups = Counter()
    workbooks = set()
    differences = []
    output = ROOT / 'hidden-contexts.jsonl.gz'
    with gzip.open(census['matrix'], 'rt', encoding='utf-8') as matrix, gzip.open(census['output'], 'rt', encoding='utf-8') as catalogues, gzip.open(output, 'xt', encoding='utf-8') as outgoing:
        for raw, catalogue in itertools.zip_longest(matrix, catalogues):
            assert raw is not None and catalogue is not None
            row, inspected = json.loads(raw), json.loads(catalogue)
            assert (row['corpus'], row['name']) == (inspected['corpus'], inspected['name'])
            counts['workbooks'] += 1
            original = inspected['sides']['original']
            candidate = inspected['sides']['sheetshrink']
            if original['status'] != 'catalogue_read_only_inspected':
                counts['original_catalogue_unavailable'] += 1
                continue
            if candidate['status'] == 'catalogue_read_only_inspected' and original['tabs'] != candidate['tabs']:
                differences.append(dict(corpus=row['corpus'], name=row['name'], original=original['tabs'], candidate=candidate['tabs']))
            for tab in original['tabs']:
                if tab['state'] not in {'hidden', 'veryHidden'}:
                    continue
                category = classify(row, tab, old, new)
                counts[category] += 1
                groups[(row['corpus'], category)] += 1
                workbooks.add((row['corpus'], row['name']))
                record = dict(corpus=row['corpus'], name=row['name'], worksheet=tab['name'],
                              stored_visibility=tab['state'], kind=tab['kind'], index=tab['index'],
                              relationship_id=tab['relationship_id'], target=tab['target'],
                              category=category, workbook_status=row['sheetshrink_validation_status'],
                              original=row['original'], original_sha256=row['original_sha256'],
                              candidate=row.get('sheetshrink'), candidate_sha256=row.get('sheetshrink_sha256'),
                              full_input_sha256_verified_by_census=False, coverage_credit=False)
                outgoing.write(json.dumps(record) + '\n')
    assert counts['workbooks'] == 40600
    proof = dict(at=time.time(), status='hidden_context_followup_scope_reconciled_not_cleared',
                 output=str(output), output_sha256=digest(output), counts=dict(counts),
                 workbooks_with_hidden_declarations=len(workbooks),
                 groups=[dict(corpus=key[0], category=key[1], count=value) for key, value in sorted(groups.items())],
                 changed_tab_catalogues=differences,
                 bindings={str(path): digest(path) for path in [Path(__file__), CENSUS, OLD_VIEWS, qualified_path,
                                                               BASE / 'new-hidden-view-pilot-plan-20261213-2412.json']},
                 coverage_credit=False,
                 verified_properties_evidence_bindings=EMPTY_BINDINGS,
                 scope='All original hidden declarations reconciled against matching explicit-view evidence and primary statuses. Identity candidates still need current source binding; dialog/chart/unbound scopes remain explicit. No whole-hidden-view, corpus completion or researcher-review claim.')
    with (ROOT / 'proof.json').open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, indent=2)
    print(json.dumps(dict(counts=dict(counts), hidden_workbooks=len(workbooks), changed_tab_catalogues=len(differences))))


if __name__ == '__main__':
    main()
