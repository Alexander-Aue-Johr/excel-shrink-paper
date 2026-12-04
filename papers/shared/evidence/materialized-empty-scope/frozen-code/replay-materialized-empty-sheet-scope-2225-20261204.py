"""Replay the tested empty-declaration scope rule; preserve all rejected and missing cases."""
import collections
import gzip
import json
from pathlib import Path
import materialized_empty_sheet_scope_2220 as method

BASE = Path(__file__).parent
OUT = BASE / 'materialized-empty-sheet-scope-replay-2225-20261204.json'


def main():
    assert not OUT.exists()
    helper = BASE / 'materialized_empty_sheet_scope_2220.py'
    control_path = BASE / 'materialized-empty-scope-controls-2221-20261204.json'
    controls = json.loads(control_path.read_bytes())
    assert controls['helper_sha256'] == method.digest(helper)
    assert controls['baseline']['scope_resolved'] is True
    assert len(controls['negative_controls']) == 29
    assert all(record['result']['scope_resolved'] is False for record in controls['negative_controls'])
    receipt_path = Path('I:/deltasieve-work/post-icde2027/materialized-empty-scope-controls-job-2222-20261204/current-v108-pixel-census.receipt.json')
    receipt = json.loads(receipt_path.read_bytes())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    census_path = BASE / 'unresolved-sheet-declaration-census-2214-20261204.json'
    census = json.loads(census_path.read_bytes())
    available = {observation['report_sha256'] for record in census['records']
                 for observation in record['observations'] if all(observation['saved_states'].values())}
    matrix = BASE / 'coverage-matrix-border-padding-1919-20261204-r7.jsonl.gz'
    assert method.digest(matrix) == census['matrix_sha256']
    records = []
    missing = []
    with gzip.open(matrix, 'rt', encoding='utf-8') as stream:
        for row in map(json.loads, stream):
            if row['sheetshrink_validation_status'] != 'producer_revision_native_done_sheet_declarations_unresolved':
                continue
            attempted = False
            for evidence in row.get('evidence_candidates', []):
                if evidence['report_sha256'] not in available:
                    continue
                attempted = True
                result = method.qualify(row, evidence)
                records.append(dict(corpus=row['corpus'], name=row['name'],
                                    original_sha256=row['original_sha256'],
                                    effective_candidate_sha256=row['sheetshrink_sha256'],
                                    observed_candidate_sha256=evidence['candidate_sha256'],
                                    report=evidence['report'], report_sha256=evidence['report_sha256'],
                                    original_evidence=evidence, result=result))
            if not attempted:
                missing.append(dict(corpus=row['corpus'], name=row['name'], reason='No complete four-state package retained'))
    accepted = [record for record in records if record['result']['scope_resolved']]
    result = dict(status='tested_scope_replay_complete_matrix_not_changed',
                  method=method.METHOD, helper_sha256=method.digest(helper),
                  controls_sha256=method.digest(control_path), controls_receipt_sha256=method.digest(receipt_path),
                  census_sha256=method.digest(census_path), matrix_sha256=method.digest(matrix),
                  records=records, missing=missing,
                  accepted_observations=len(accepted),
                  accepted_workbooks=len({(record['corpus'],record['name']) for record in accepted}),
                  rejected_observations=len(records)-len(accepted),
                  scope='Partial worksheet-scope evidence only. No native run or matrix status is created. Integration must preserve every existing observation/failure and retain unresolved declarations for rejected or missing cases.')
    with OUT.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({key:value for key,value in result.items() if key not in ('records','missing')}))


if __name__ == '__main__':
    main()
