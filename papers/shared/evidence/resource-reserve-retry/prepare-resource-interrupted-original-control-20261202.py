"""Freeze one exact-input original control after a verified reserve interruption."""
import gzip
import hashlib
import json
from pathlib import Path
from native_assignment_release import digest, load_resource_retry

BASE = Path(__file__).parent
WORK = Path('G:/deltasieve-work/post-icde2027')
proof_path = BASE / 'resource-reserve-retry-014600-20261202.json'
_, _, identity = load_resource_retry(proof_path)
assert identity[2] == identity[3]
inventory = BASE / 'all-corpus-validation-inventory-column-geometry-v73-staged-20261202.jsonl.gz'
with gzip.open(inventory, 'rt', encoding='utf-8') as stream:
    matches = [row for row in map(json.loads, stream)
               if (row['corpus'], row['name'], row.get('original_sha256'), row.get('sheetshrink_sha256')) == identity]
assert len(matches) == 1
row = matches[0]
for queue in BASE.glob('identity-com-native-*-20261201-queue.jsonl.gz'):
    with gzip.open(queue, 'rt', encoding='utf-8') as stream:
        assert not any((old['corpus'], old['name'], old['original_sha256'], old['candidate_sha256']) == identity
                       for old in map(json.loads, stream)), 'Exact identity already has a frozen original-control assignment'
assert digest(row['original']) == digest(row['sheetshrink']) == identity[2]
name = 'identity-com-native-v73-resource-reserve-1-20261201'
queue = BASE / (name + '-queue.jsonl.gz')
assert not queue.exists() and not (WORK / name).exists()
record = {
    'corpus': row['corpus'], 'name': row['name'],
    'original': row['original'], 'candidate': row['sheetshrink'],
    'original_sha256': identity[2], 'candidate_sha256': identity[3],
    'producer_revision_lineage': row['producer_revision_lineage'],
}
with gzip.open(queue, 'xt', encoding='utf-8') as stream:
    stream.write(json.dumps(record) + '\n')
runtime_path = BASE / 'identity-owned-recovery-runtime-v4-20261201.json'
runtime = json.loads(runtime_path.read_text())
assert runtime['admission_status'] == 'qualified_for_original_only_exact_identity_controls'
assert digest(Path(runtime['runtime']) / 'excel-rebuild.exe') == runtime['binary_sha256']
summary = {
    'runtime_manifest': runtime_path.name,
    'runtime_manifest_sha256': digest(runtime_path),
    'total': 1, 'queue_sha256': digest(queue), 'corpora': {'datagov': 1},
    'producer_revision_inventory': {'path': str(inventory), 'sha256': digest(inventory)},
    'resource_retry_proof': {'path': str(proof_path), 'sha256': digest(proof_path)},
    'scope': 'Prepared original-only native opening and full rebuild. Exact input bytes; no paired pixels or new validated result until qualification.',
}
(BASE / (name + '-summary.json')).write_text(json.dumps(summary, indent=2))
print(json.dumps({'name': name, 'total': 1, 'input_identity': identity}, indent=2))
