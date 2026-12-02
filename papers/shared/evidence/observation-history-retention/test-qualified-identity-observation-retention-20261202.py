"""Synthetic nonzero-pixel controls complement the five historical real-row tests."""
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
    original = next(row for row in map(json.loads, stream)
                    if row.get('native_identity_evidence') and row.get('evidence_candidates'))
record = original['native_identity_evidence']
sheet_name = next(sheet['name'] for sheet in original['worksheets'] if not sheet.get('issue'))
checks = []
for method, prefix in (
        ('current_native_verified_workflow', 'native_current_workflow_completed'),
        ('native_reused_via_identical_zip_payloads', 'producer_payload_reused_native')):
    row = copy.deepcopy(original)
    observation = {
        'report': 'synthetic-fixture-only-not-a-corpus-report',
        'report_sha256': 'synthetic-fixture-only-not-a-report-digest',
        'capture_policy': 'synthetic-fixture-only',
        'original_sha256': row['original_sha256'],
        'candidate_sha256': row['sheetshrink_sha256'],
        'methodology_status': method, 'different_regions': 1,
        'researcher_reviewed': False,
        'sheet_observations': {sheet_name: {
            'observations': 1, 'pixel_comparisons': 3, 'differences': 1,
            'unproved_capture_extent_exclusions': 0,
        }},
    }
    row['evidence_candidates'] = [observation]
    reconcile.attach_native_identity(row, record)
    assert row['evidence_candidates'] == [observation]
    assert row['sheetshrink_validation_status'] == prefix + '_with_findings'
    sheet = next(sheet for sheet in row['worksheets'] if sheet['name'] == sheet_name)
    assert sheet['pixel_comparisons_recorded'] == 3
    assert sheet['validation_status'] == 'visual_review_required'
    assert observation['researcher_reviewed'] is False
    first = copy.deepcopy(row)
    reconcile.attach_native_identity(row, record)
    assert row == first
    observation['sheet_observations'][sheet_name]['unproved_capture_extent_exclusions'] = 1
    reconcile.attach_native_identity(row, record)
    assert row['capture_extent_review_required'] is True
    assert row['sheetshrink_validation_status'] == 'producer_revision_native_capture_extent_requires_review'
    assert row['evidence_candidates'] == [observation]
    checks.append(method)

proof = {
    'status': 'passed', 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'synthetic_qualified_observation_methods': checks,
    'checks': ['nonzero pixel counts retained', 'finding retained', 'visual review required retained',
               'capture extent concern retained', 'idempotent admission'],
    'scope': 'Synthetic observations exercise the qualified branches with actual identity-verification I/O. They are never emitted into a corpus ledger and are not new native comparisons or researcher reviews.',
}
output = BASE / 'qualified-identity-observation-retention-checks-20261202.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
print(json.dumps(proof))
