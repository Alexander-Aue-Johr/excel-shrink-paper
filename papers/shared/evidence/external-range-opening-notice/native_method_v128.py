"""Recognize the admitted notice asset bundle without a same-binary fallback."""

from pathlib import Path

import native_method_v127 as previous
from external_range_notice_native_method_gate import command_argument, matches_notice_native_method, same_path
from notice_native_evidence import verify_native_source_receipts, verify_receipt_sources


BASE = Path(__file__).parent
BINARY = previous.BINARY
POLICY = previous.POLICY
ADMISSION = BASE / 'runtime-external-range-notice-v128-admission-20261211-307.json'
ADMISSION_SHA256 = '4f8112ab19c1e2ec64336b8340d240f6ef92436910423b5fc235323767772cb0'
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    old = previous.verify_admission()
    assert digest(previous.ADMISSION) == admission['baseline_admission_sha256']
    assert admission['status'] == 'qualified_for_local_production'
    assert admission['purpose'] == 'comparison_runtime_assets_only'
    assert admission['runtime_asset_revision'] == 128
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    stage = bound_document(admission['stage_manifest'], admission['stage_manifest_sha256'])
    qualification = bound_document(admission['qualification_proof'], admission['qualification_proof_sha256'])
    closed = bound_document(admission['qualification_job_receipt'], admission['qualification_job_receipt_sha256'])
    assert closed['returncode'] == 0 and closed['job_counters']['active_processes'] == 0
    assert qualification['stage_sha256'] == admission['stage_manifest_sha256']
    assert qualification['baseline_admission_sha256'] == admission['baseline_admission_sha256']
    assert [item['different_regions'] for item in qualification['records']] == [0, 1, 0, 0, 1, 2, 1, 0, 2]
    assert len(qualification['workflow_mutations_rejected']) == 135
    assert len(qualification['preparation_mutations_rejected']) == 72
    assert len(qualification['notice_mutations_rejected']) == 218
    assert digest(BASE / 'external_range_notice_native_method_gate.py') == admission['method_gate_sha256']
    assert digest(BASE / 'notice_native_evidence.py') == admission['source_evidence_helper_sha256']
    assert all(digest(Path(path)) == identity for path, identity in qualification['bindings'].items())
    assert stage['runtime'] == admission['runtime'] and stage['binary_sha256'] == BINARY
    assert all(digest(Path(stage['runtime']) / name) == identity for name, identity in stage['files'].items())
    baseline = bound_document(old['build_manifest'], old['build_manifest_sha256'])
    assert stage['baseline_bundle_sha256'] == old['build_manifest_sha256']
    assert set(stage['files']) - set(baseline['files']) == {
        'office-capture/TargetedExternalRangeNotice.psm1',
        'office-capture/acknowledge-external-range-notice.ps1',
        'office-capture/tests/external-range-layout-notice.tests.ps1',
    }
    assert {name for name in baseline['files'] if stage['files'][name] != baseline['files'][name]} == {
        'office-capture/OpeningDialogKinds.psm1', 'office-capture/TargetedResident.psm1',
    }
    return admission


def current_native_method(record):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    receipt = bound_document(record['receipt'], record['receipt_sha256'])
    claims_notice_bundle = 'opening_notice_evidence' in receipt
    hashes = receipt.get('binary_hashes', {})
    if not claims_notice_bundle and BINARY not in set(hashes.values()):
        return previous.current_native_method(record)

    # Both asset bundles intentionally use the same executable. First bind the
    # actual immutable source commands, so changing an adapter cannot select the
    # old branch or omit an observed acknowledgement.
    verify_native_source_receipts(record, receipt)
    command = receipt['native']['command']
    if not claims_notice_bundle:
        old = previous.verify_admission()
        runtime = Path(old['runtime'])
        if (not same_path(command_argument(command, '-Binary'), runtime / 'deltasieve.exe')
                or not same_path(command_argument(command, '-File'), runtime / 'office-capture/run-targeted-comparison.ps1')):
            return False
        return previous.current_native_method(record)

    admission = verify_admission()
    report = bound_document(record['report'], record['report_sha256'])
    bound_document(Path(record['report']).parent / 'bundle.json', record['bundle_sha256'])
    if not matches_notice_native_method(
        record, receipt, report, binary_sha256=BINARY, capture_policy=POLICY,
        runtime_assets_sha256=admission['stage_manifest_sha256'], runtime_root=admission['runtime'],
    ):
        return False
    return verify_receipt_sources(record, receipt, admission['stage_manifest'])
