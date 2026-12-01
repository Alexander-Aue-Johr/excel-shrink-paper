"""Freeze v61 positive and visible-negative controls before isolated native execution."""
import collections
import gzip
import hashlib
import json
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
NAME = 'empty-fill-v61-native-20261201'
OLD = 'style-editor-metadata-v59-native-20261201'
manifest_path = BASE / 'runtime-empty-fill-identity-v61-20261201.json'
manifest = json.loads(manifest_path.read_text())
assert manifest['admission_status'] == 'isolated_empty_fill_identity_native_qualification_pending'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


with gzip.open(BASE / (OLD + '-queue.jsonl.gz'), 'rt') as stream:
    rows = list(map(json.loads, stream))
for index, row in enumerate(rows, 992011):
    row['queue_index'] = index
    row['diagnostic_scope'] = 'v61 guard repeat: ' + row['diagnostic_scope']
fixture_root = WORK / 'empty-fill-v60-native-fixture-inputs-20261201'
rows.append({
    'queue_index': 992016,
    'corpus': 'synthetic',
    'name': 'NFRL-style-red-fill-negative.xlsx',
    'original': str(fixture_root / 'original.xlsx'),
    'sheetshrink': str(fixture_root / 'paint-negative.xlsx'),
    'original_sha256': digest(fixture_root / 'original.xlsx'),
    'sheetshrink_sha256': digest(fixture_root / 'paint-negative.xlsx'),
    'diagnostic_scope': 'Deliberate red fill in an actual NFRL XF, expected targeted pixel finding; not a producer output.',
})
with gzip.open(BASE / 'production-v58-worker5-batch0005-next200-20261201-queue.jsonl.gz', 'rt') as stream:
    nfrl = next(row for row in map(json.loads, stream) if row['queue_index'] == 7238)
nfrl.update(queue_index=992017, diagnostic_scope='Exact NFRL input pair after guarded empty-fill qualification; 600-second operation budget, unchanged 12GiB owned job. Previous allocation failure and opening timeout retained.')
rows.append(nfrl)
queue = BASE / (NAME + '-queue.jsonl.gz')
assert not queue.exists()
with gzip.open(queue, 'wt', encoding='utf-8') as stream:
    for row in rows:
        stream.write(json.dumps(row) + '\n')
summary = json.loads((BASE / (OLD + '-summary.json')).read_text())
summary.update(
    total=len(rows), queue_sha256=digest(queue),
    shared_profile_pool=str(WORK / (NAME + '-profiles')),
    profile_slot_limit=2, worker_count=1,
    corpora=dict(collections.Counter(row['corpus'] for row in rows)),
    runtime_manifest_sha256=digest(manifest_path), runtime_binary_sha256=manifest['binary_sha256'],
    scope='Isolated v61 qualification. Seven controls, no production admission, migration, or human review.',
)
(BASE / (NAME + '-summary.json')).write_text(json.dumps(summary, indent=2))
script = (BASE / ('run-' + OLD + '.py')).read_text()
script = script.replace(OLD, NAME)
script = script.replace('runtime-style-editor-metadata-v59-20261201', 'runtime-empty-fill-identity-v61-20261201')
script = script.replace('isolated_style_editor_metadata_native_qualification_pending', 'isolated_empty_fill_identity_native_qualification_pending')
script = script.replace("'-OperationTimeoutSeconds', '180'", "'-OperationTimeoutSeconds', '600'")
output = BASE / ('run-' + NAME + '.py')
assert not output.exists()
output.write_text(script)
print(str(output), flush=True)
