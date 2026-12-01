"""Verify implicit-coordinate retries and preservation controls without claiming new pixels."""
import gzip
import hashlib
import json
import time
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    manifest_path = BASE / 'runtime-implicit-cell-font-scan-producer-v63-20261201.json'
    manifest = json.loads(manifest_path.read_text())
    binary = Path(manifest['runtime']) / 'sheetshrink.exe'
    assert digest(binary) == manifest['binary_sha256']
    assert all(record['returncode'] == 0 and record['job_counters']['active_processes'] == 0
               for record in manifest['tests_and_build'])
    preservation_path = BASE / 'implicit-cell-font-scan-v63-preservation-qualification-proof-20261201.json'
    preservation = json.loads(preservation_path.read_text())
    assert preservation['producer_binary_sha256'] == manifest['binary_sha256']
    assert len(preservation['prior_producer_comparisons']) == 12
    assert all(row['all_zip_part_payloads_identical'] for row in preservation['prior_producer_comparisons'])
    preservation_root = WORK / 'implicit-cell-font-scan-v63-preservation-qualification-20261201'
    prior_root = WORK / 'font-usage-v55-producer-qualification-20261201'
    for row in preservation['prior_producer_comparisons']:
        assert digest(prior_root / 'optimized' / row['name']) == row['prior_sha256']
        assert digest(preservation_root / 'optimized' / row['name']) == row['candidate_sha256']
    for row in preservation['controls']:
        assert digest(preservation_root / 'input' / row['name']) == row['source_sha256']
        assert digest(preservation_root / 'optimized' / row['name']) == row['candidate_sha256']
    for phase in ['producer', 'cell-audit']:
        execution = json.loads((preservation_root / (phase + '.receipt.json')).read_text())
        assert execution['returncode'] == 0 and execution['job_counters']['active_processes'] == 0
    summary_path = preservation_root / 'cell-audit/summary.json'
    assert digest(summary_path) == preservation['cell_audit_summary_sha256']
    summary = json.loads(summary_path.read_text())
    assert summary['total'] == 12
    assert all(row['status'] == 'equal_cell_contents' and row['difference_records'] == 0 for row in summary['pairs'])
    real_root = WORK / 'implicit-cell-font-scan-v63-real-controls-20261201'
    receipt_path = real_root / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    assert receipt['binary_sha256'] == manifest['binary_sha256']
    assert receipt['summary'] == dict(total=2, processed=2, preserved=0, skipped=0, failed=0)
    assert digest(real_root / 'batch-report.json') == receipt['report_sha256']
    with gzip.open(BASE / 'coverage-matrix-20261201-r2.jsonl.gz', 'rt') as stream:
        current = {row['name']: row for row in map(json.loads, stream) if row['corpus'] == 'datagov'}
    controls = []
    for row in receipt['inputs']:
        old = current[row['name']]
        native = old['native_identity_evidence']
        expected = row['original_sha256']
        assert digest(old['original']) == digest(row['output']) == expected
        assert row['output_identical_to_original']
        assert native['original_sha256'] == native['candidate_sha256'] == expected
        assert native['status'] == 'input_identity_and_native_original_rebuild_verified'
        assert native['paired_pixel_comparison_performed'] is False
        for key in ['receipt', 'report']:
            assert digest(native[key]) == native[key + '_sha256']
        bundle = Path(native['report']).parent / 'bundle.json'
        assert digest(bundle) == native['bundle_sha256']
        controls.append(dict(name=row['name'], original_sha256=expected, candidate_sha256=expected,
                             output=row['output'], native_identity_evidence=native,
                             scope='Exact input/output bytes; existing native original full rebuild reused. No new paired pixel comparison.'))
    original_log = WORK / 'all-corpus-font-usage-v55-shadow-20261201/datagov/producer.log'
    raw = original_log.read_bytes()
    offset = 0
    errors = []
    for line in raw.splitlines(keepends=True):
        if b'original_font_usage_failed' in line:
            errors.append(dict(byte_offset=offset, raw_line=line.decode('utf-8'), line_sha256=hashlib.sha256(line).hexdigest()))
        offset += len(line)
    assert len(errors) == 2
    proof = dict(created=time.time(), status='compatibility_controls_verified', producer_binary_sha256=manifest['binary_sha256'],
                 producer_manifest_sha256=digest(manifest_path), preservation_proof_sha256=digest(preservation_path),
                 real_receipt=str(receipt_path), real_receipt_sha256=digest(receipt_path), controls=controls,
                 original_failure_log=str(original_log), original_failure_log_sha256=hashlib.sha256(raw).hexdigest(),
                 original_failures=errors,
                 limitations=['No new native paired images were needed because both retry outputs are byte-identical to their originals.',
                              'The twelve other preservation controls prove unchanged prior ZIP part payloads, not an exhaustive whole-corpus rerun.',
                              'Styled empty implicit-coordinate cells still require an explicit conservative unsupported-input decision.'])
    target = BASE / 'implicit-cell-font-scan-v63-qualification-proof-20261201.json'
    assert not target.exists()
    target.write_text(json.dumps(proof, indent=2))
    print(json.dumps({'proof':str(target), 'sha256':digest(target), 'real_controls':len(controls), 'preservation_controls':12}), flush=True)


if __name__ == '__main__':
    main()
