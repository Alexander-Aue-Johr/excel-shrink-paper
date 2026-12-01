"""Admit the isolated metadata rule after completed positive and visible negatives."""
import hashlib
import json
import time
from pathlib import Path

BASE = Path(r'J:\deltasieve-work\post-icde2027\paper-aligned')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


manifest_path = BASE / 'runtime-custom-property-background-v65-20261201.json'
manifest = json.loads(manifest_path.read_text())
proof_path = BASE / 'custom-property-background-v65-native-qualification-proof-20261201-r2.json'
proof = json.loads(proof_path.read_text())
assert proof['status'] == 'native_positive_and_two_visible_negatives_verified'
assert proof['binary_sha256'] == manifest['binary_sha256']
assert proof['build_manifest_sha256'] == digest(manifest_path)
assert {record['index'] for record in proof['records']} == {993001, 993002, 993005}
assert digest(Path(manifest['runtime']) / 'deltasieve.exe') == manifest['binary_sha256']
continuity_path = BASE / 'custom-property-background-v65-source-continuity-20261201.json'
assert not json.loads(continuity_path.read_text())['lifecycle_source_changes']
previous_manifest = json.loads((BASE / 'runtime-empty-fill-identity-v61-20261201.json').read_text())
old_assets = Path(previous_manifest['runtime']) / 'office-capture'
new_assets = Path(manifest['runtime']) / 'office-capture'
old_paths = {path.relative_to(old_assets) for path in old_assets.rglob('*') if path.is_file()}
new_paths = {path.relative_to(new_assets) for path in new_assets.rglob('*') if path.is_file()}
assert old_paths == new_paths
asset_hashes = {}
for relative in sorted(old_paths):
    assert digest(old_assets / relative) == digest(new_assets / relative)
    asset_hashes[relative.as_posix()] = digest(new_assets / relative)
asset_proof = BASE / 'custom-property-background-v65-native-asset-continuity-20261201.json'
asset_proof.write_text(json.dumps({'verified': time.time(), 'assets': asset_hashes,
                                  'scope': 'Exact runtime native asset equality to qualified v61.'}, indent=2))
previous_admission = BASE / 'runtime-empty-fill-identity-v61-admission-20261201.json'
assert json.loads(previous_admission.read_text())['status'] == 'qualified_for_local_production'
admission = {
    'status': 'qualified_for_local_production', 'created': time.time(),
    'capture_policy': 'targeted-content-grid-v65',
    'build_manifest_sha256': digest(manifest_path), 'binary_sha256': manifest['binary_sha256'],
    'qualification_proof_sha256': digest(proof_path),
    'inherited_lifecycle_admission_sha256': digest(previous_admission),
    'native_asset_continuity_sha256': digest(asset_proof),
    'source_continuity_sha256': digest(continuity_path),
    'retained_review_findings': json.loads(previous_admission.read_text()).get('retained_review_findings', []),
    'scope': ('Closed worksheet custom-property metadata for existing finite background bounds. '
              'Actual positive input pair and visible value/paint negatives verified. Unbounded global paint '
              'rejection and normalized initial fixture retained separately. Existing live queues remain frozen; '
              'use only for new explicitly bound batches. No human review, complete-corpus or48hour stability claim.'),
}
path = BASE / 'runtime-custom-property-background-v65-admission-20261201.json'
assert not path.exists()
path.write_text(json.dumps(admission, indent=2))
print(json.dumps({'admission': str(path), 'sha256': digest(path), 'native_assets_unchanged': len(asset_hashes)}))
