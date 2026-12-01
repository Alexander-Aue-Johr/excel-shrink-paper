"""Qualify the narrow background rule with unchanged inputs and a visible control."""
from pathlib import Path
import gzip
import importlib.util
import json
import time

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
spec = importlib.util.spec_from_file_location('audit', BASE / 'qualify-archive-evidence-20261201.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
name = 'empty-consolidation-v56-native-20261201'
assert json.loads((BASE / (name + '-state.json')).read_text())['status'] == 'attempts_completed'
manifest_path = BASE / 'runtime-empty-consolidation-v56-20261201.json'
manifest = json.loads(manifest_path.read_text())
tests_path = BASE / 'v56-outer-test-summary-and-assets-proof-20261201.json'
tests = json.loads(tests_path.read_text())
assert tests['manifest_sha256'] == audit.digest(manifest_path)
assert tests['binary_sha256'] == manifest['binary_sha256']
assert tests['outer_test_results'][0]['passed'] == 260
assert tests['outer_test_results'][1]['passed'] == 22
assert audit.digest(Path(manifest['runtime']) / 'deltasieve.exe') == manifest['binary_sha256']
baseline = json.loads((BASE / 'case5349-v52-complete-baseline-proof-20261201.json').read_text())
with gzip.open(BASE / (name + '-queue.jsonl.gz'), 'rt') as stream:
    rows = list(map(json.loads, stream))
assert len(rows) == 2
records = []
for index, row in enumerate(rows):
    directory = WORK / name / f"case-{row['queue_index']:06}"
    receipt_path = directory / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    assert receipt['differences'] == index
    assert receipt['status'] == ('completed_no_differences' if index == 0 else 'completed_with_findings')
    assert all(receipt[phase]['returncode'] == 0 and receipt[phase]['job_counters']['active_processes'] == 0 for phase in ['native', 'retention'])
    assert audit.digest(Path(row['original'])) == row['original_sha256'] == receipt['original_sha256']
    assert audit.digest(Path(row['sheetshrink'])) == row['sheetshrink_sha256'] == receipt['sheetshrink_sha256']
    if index == 0:
        assert row['original_sha256'] == baseline['source_sha256']
        assert row['sheetshrink_sha256'] == baseline['candidate_sha256']
    report_path = directory / 'retained/report.json'
    report, missing = audit.verify_bundle(report_path)
    assert not missing and report['capture_policy'] == 'targeted-content-grid-v56'
    assert report['capture_counts']['OR'] == report['capture_counts']['SDR'] > 0
    observations = [item for comparison in report['comparisons'] for item in comparison['findings']]
    assert all(item['pixels_compared'] for item in observations)
    assert not any(item.get(flag, False) for item in observations for flag in ['blank_margin_ignored', 'capture_extent_ignored', 'empty_geometry_ignored', 'geometry_differs', 'rendering_differs'])
    differences = [item for item in observations if item['pixels_differ']]
    assert len(differences) == index
    if index:
        assert differences[0]['sheet'] == 'Taxa Data Complete'
        assert differences[0]['cell'] == 'A1:AQ117'
    coverage = next(item for item in report['content_coverage'] if item['sheet'] == 'Taxa Data Complete')
    assert coverage['inactive_empty_data_consolidation'] is True
    assert coverage['background_tail_sampling'] is True
    assert coverage['content_envelope_with_one_cell_margin']['bottom'] == 117
    # This execution strategy always rebuilds; it does not serialize the model's
    # optional rebuild-check catalogue. The unit fixture checks that catalogue.
    assert all(report['state_decisions'][lane] == {'method': 'inplace-rebuild', 'status': 'observed'} for lane in ['OR', 'SDR'])
    records.append({'name': row['name'], 'negative_control': bool(index),
                    'source_sha256': row['original_sha256'], 'candidate_sha256': row['sheetshrink_sha256'],
                    'elapsed_seconds': receipt['finished'] - receipt['started'],
                    'capture_counts': report['capture_counts'], 'differences': index,
                    'all_bundle_files_verified': True, 'native_and_retention_jobs_empty': True,
                    'receipt_sha256': audit.digest(receipt_path), 'report_sha256': audit.digest(report_path),
                    'bundle_sha256': audit.digest(directory / 'retained/bundle.json')})
proof = {'finished': time.time(), 'binary_sha256': manifest['binary_sha256'],
         'manifest_sha256': audit.digest(manifest_path), 'test_and_assets_proof_sha256': audit.digest(tests_path),
         'baseline': baseline, 'controls': records,
         'observed_runtime_ratio': baseline['elapsed_seconds'] / records[0]['elapsed_seconds'],
         'scope': 'One real same-input comparison and a one-cell visible negative. Observed timings include retention under concurrent work; not a controlled throughput benchmark or universal speedup.'}
output = BASE / 'empty-consolidation-v56-native-qualification-proof-20261201.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
admission = {'status': 'qualified_for_local_production', 'created': time.time(),
             'build_manifest_sha256': audit.digest(manifest_path), 'binary_sha256': manifest['binary_sha256'],
             'qualification_proof_sha256': audit.digest(output), 'capture_policy': manifest['capture_policy'],
             'scope': 'Only attribute-free empty standard-namespace worksheet-level dataConsolidate marker qualifies background extent. Rebuild blockers and capture assets remain unchanged. Immutable build receipt retains its initial pending label; this separate pinned admission supersedes that label.'}
admission_path = BASE / 'runtime-empty-consolidation-v56-admission-20261201.json'
assert not admission_path.exists()
admission_path.write_text(json.dumps(admission, indent=2))
print(json.dumps(proof), flush=True)
