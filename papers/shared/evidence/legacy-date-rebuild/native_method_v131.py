"""Recognize admitted informational formula-reference notices without a same-binary downgrade."""

from pathlib import Path

import native_method_v130 as previous
from formula_reference_notice_native_method_gate import matches_formula_notice_native_method
from formula_reference_notice_evidence import verify_formula_notice_sources
from external_range_notice_native_method_gate import command_argument, same_path
from notice_native_evidence import verify_native_source_receipts, verify_receipt_sources

BASE = Path(__file__).parent
BINARY = previous.BINARY
POLICY = previous.POLICY
ADMISSION = BASE / 'runtime-formula-reference-v131-admission-20261211-496.json'
ADMISSION_SHA256 = '090213eae79e7c8081b97eb2385e8506709fab8b13a06e3cde2e01cfe5b969e9'
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    old = previous.verify_admission()
    assert digest(previous.ADMISSION) == admission['baseline_admission_sha256']
    assert admission['status'] == 'qualified_for_local_production'
    assert admission['purpose'] == 'comparison_runtime_assets_only'
    assert admission['runtime_asset_revision'] == 131
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    stage = bound_document(admission['stage_manifest'], admission['stage_manifest_sha256'])
    qualification = bound_document(admission['qualification_proof'], admission['qualification_proof_sha256'])
    closed = bound_document(admission['qualification_job_receipt'], admission['qualification_job_receipt_sha256'])
    focused = bound_document(admission['focused_tests'], admission['focused_tests_sha256'])
    assert closed['returncode'] == 0 and closed['job_counters']['active_processes'] == 0
    assert focused['stage_sha256'] == admission['stage_manifest_sha256']
    assert [item['returncode'] for item in focused['results']] == [0, 0, 0, 0]
    assert qualification['stage_sha256'] == admission['stage_manifest_sha256']
    assert qualification['baseline_admission_sha256'] == admission['baseline_admission_sha256']
    assert [item['different_regions'] for item in qualification['records']] == [0,2,0,1,0,1,0,2,1,0,1]
    for field, count in [('workflow_mutations_rejected', 165), ('preparation_mutations_rejected', 88),
                         ('notice_mutations_rejected', 254), ('arithmetic_mutations_rejected', 220), ('legacy_date_mutations_rejected', 220), ('formula_notice_mutations_rejected', 221)]:
        assert len(qualification[field]) == count
    assert digest(BASE / 'formula_reference_notice_native_method_gate.py') == admission['method_gate_sha256']
    assert digest(BASE / 'formula_reference_notice_evidence.py') == admission['source_evidence_helper_sha256']
    assert all(digest(Path(path)) == identity for path, identity in qualification['bindings'].items())
    assert stage['runtime'] == admission['runtime'] and stage['binary_sha256'] == BINARY
    assert all(digest(Path(stage['runtime']) / name) == identity for name, identity in stage['files'].items())
    baseline = bound_document(old['stage_manifest'], old['stage_manifest_sha256'])
    assert stage['baseline_bundle_sha256'] == old['stage_manifest_sha256']
    assert set(stage['files']) - set(baseline['files']) == {'office-capture/TargetedSingleOkNotice.psm1', 'office-capture/acknowledge-single-ok-notice.ps1', 'office-capture/tests/formula-reference-notice.tests.ps1'}
    assert {name for name in baseline['files'] if stage['files'][name] != baseline['files'][name]} == {
        'office-capture/OpeningDialogKinds.psm1', 'office-capture/TargetedResident.psm1',
    }
    return admission


def current_native_method(record):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    receipt = bound_document(record['receipt'], record['receipt_sha256'])
    if BINARY not in set(receipt.get('binary_hashes', {}).values()):
        return previous.current_native_method(record)
    # Route by immutable source commands before considering an older asset
    # revision. Omitted notice metadata cannot turn131 into130.
    verify_native_source_receipts(record, receipt)
    admission = verify_admission()
    runtime = Path(admission['runtime'])
    command = receipt['native']['command']
    claims_runtime = (
        same_path(command_argument(command, '-Binary'), runtime / 'deltasieve.exe')
        or same_path(command_argument(command, '-File'), runtime / 'office-capture/run-targeted-comparison.ps1')
    )
    if not claims_runtime:
        return previous.current_native_method(record)
    report = bound_document(record['report'], record['report_sha256'])
    bound_document(Path(record['report']).parent / 'bundle.json', record['bundle_sha256'])
    if not matches_formula_notice_native_method(
        record, receipt, report, binary_sha256=BINARY, capture_policy=POLICY,
        runtime_assets_sha256=admission['stage_manifest_sha256'], runtime_root=admission['runtime'],
    ):
        return False
    return verify_formula_notice_sources(record, receipt, admission['stage_manifest'])
