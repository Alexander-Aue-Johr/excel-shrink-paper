"""Check real observation replay without writing another coverage matrix."""
import copy
import gzip
import importlib.util
import json
import time
from pathlib import Path
from native_method_v97 import current_native_method
from producer_revision_evidence import digest

BASE = Path(__file__).parent
SOURCE = BASE / 'coverage-matrix-empty-tail-height-1232-20261204-r17.jsonl.gz'
OBSERVATIONS = BASE / 'qualified-current-producer-native-1568-20261204.jsonl.gz'
BUILDER = BASE / 'build-producer-revision-coverage-empty-tail-1576-20261204.py'
OUTPUT = BASE / 'native-observation-replay-idempotency-1583-20261204.json'


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        yield from map(json.loads, stream)


def main():
    assert not OUTPUT.exists()
    spec = importlib.util.spec_from_file_location('builder', BUILDER)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    builder.coverage.current_native_method = current_native_method
    qualified = {(row['corpus'], row['name']) for row in rows(OBSERVATIONS)}
    checked = 0
    differences = []
    for row in rows(SOURCE):
        if (row['corpus'], row['name']) not in qualified:
            continue
        before = copy.deepcopy(row)
        builder.attach_observations(row, row['evidence_candidates'], reused=False)
        if row != before:
            differences.append(dict(corpus=row['corpus'], name=row['name'], changed_fields=[key for key in set(row) | set(before) if row.get(key) != before.get(key)]))
        checked += 1
    assert checked == len(qualified) == 1061
    proof = dict(at=time.time(), status='actual_native_observation_replay_idempotent' if not differences else 'actual_replay_differences_require_investigation', source_sha256=digest(SOURCE), observations_sha256=digest(OBSERVATIONS), builder_sha256=digest(BUILDER), checked_records=checked, differences=differences, scope='Read-only recomputation over1061 current input-bound observations. No source matrix, native result, raw image, finding or review status changed.')
    OUTPUT.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(dict(status=proof['status'], checked=checked, differences=len(differences))))
    assert not differences


if __name__ == '__main__':
    main()
