"""Exercise identity admission against the five real rows whose pixels were cleared."""
import copy
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

BASE = Path(__file__).parent
source = BASE / 'build-producer-revision-coverage-20261201.py'
spec = importlib.util.spec_from_file_location('reconcile', source)
reconcile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reconcile)
with gzip.open(BASE / 'coverage-matrix-column-geometry-v73-20261202-r2.jsonl.gz', 'rt', encoding='utf-8') as stream:
    cases = [row for row in map(json.loads, stream)
             if row.get('native_identity_evidence') and row.get('evidence_candidates')]
assert len(cases) == 5
for original in cases:
    row = copy.deepcopy(original)
    record = copy.deepcopy(row['native_identity_evidence'])
    observations = copy.deepcopy(row['evidence_candidates'])
    pixel_counts = [sheet.get('pixel_comparisons_recorded') for sheet in row['worksheets']]
    reconcile.attach_native_identity(row, record)
    assert row['evidence_candidates'] == observations
    assert [sheet.get('pixel_comparisons_recorded') for sheet in row['worksheets']] == pixel_counts
    assert row['sheetshrink_validation_status'] == original['sheetshrink_validation_status']
    before_retry = copy.deepcopy(row)
    reconcile.attach_native_identity(row, record)
    assert row == before_retry
    historical = copy.deepcopy(record)
    historical['scope'] = 'Synthetic prior-observation fixture; never exported as corpus evidence'
    row['native_identity_evidence'] = historical
    reconcile.attach_native_identity(row, record)
    assert row['native_identity_history'] == [historical]
    assert row['evidence_candidates'] == observations
    foreign = dict(record, candidate_sha256='foreign-input-fixture')
    try:
        reconcile.attach_native_identity(row, foreign)
    except ValueError:
        pass
    else:
        raise AssertionError('Foreign input identity accepted')

proof = {
    'status': 'passed', 'real_cases': [row['name'] for row in cases],
    'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'checks': ['raw pixel observations retained', 'worksheet pixel counts retained',
               'review status retained', 'idempotent repeated admission',
               'distinct prior identity retained in history', 'foreign identity rejected'],
    'scope': 'Read-only real evidence tests; synthetic history fixtures are not corpus observations.',
}
output = BASE / 'identity-observation-retention-checks-20261202.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
print(json.dumps(proof))
