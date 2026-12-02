"""Check retry selection and preserve the original-only route for exact identities."""
import gzip
import importlib.util
import json
import time
from pathlib import Path

BASE = Path(__file__).parent
spec = importlib.util.spec_from_file_location('prepare', BASE / 'prepare-next-native-batch-20261201.py')
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)
proof = json.loads((BASE / 'resource-reserve-retry-authorization-checks-20261202.json').read_text())
identities = {tuple(item['identity']) for item in proof['verified_resource_retries']}
keys = {identity[:2] for identity in identities}
with gzip.open(BASE / 'all-corpus-validation-inventory-column-geometry-v73-staged-20261202.jsonl.gz', 'rt', encoding='utf-8') as stream:
    rows = [row for row in map(json.loads, stream) if (row['corpus'], row['name']) in keys]
with gzip.open(BASE / 'coverage-matrix-column-geometry-v73-20261202-r7.jsonl.gz', 'rt', encoding='utf-8') as stream:
    coverage = {(row['corpus'], row['name']): row for row in map(json.loads, stream)
                if (row['corpus'], row['name']) in keys}
selected, held = prepare.pending_revision_rows(rows, coverage, set(), set(), retry_resource_reserve=True)
assert len(selected) == 2
assert held['exact_identity_requires_native_original_control'] == 1
assigned = {(row['corpus'], row['name'], row['original_sha256'], row['sheetshrink_sha256'])
            for row in selected}
assert not prepare.pending_revision_rows(rows, coverage, assigned, set(), retry_resource_reserve=True)[0]
result = {
    'created': time.time(),
    'status': 'passed',
    'paired_retry_names': [row['name'] for row in selected],
    'original_only_retry_names': [row['name'] for row in rows
                                  if row['original_sha256'] == row['sheetshrink_sha256']],
    'already_assigned_current_inputs_blocked': True,
    'scope': 'Selection checks only; exact-byte identity is not represented as a paired pixel result.',
}
(BASE / 'resource-reserve-retry-selection-checks-20261202.json').write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
