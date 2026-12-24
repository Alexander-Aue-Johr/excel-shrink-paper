"""Recognize admitted private sheet-ID normalization without downgrading its evidence."""

from pathlib import Path

import native_method_v131 as previous
from duplicate_sheet_id_native_method_gate import matches_sheet_id_native_method
from duplicate_sheet_id_evidence import verify_sheet_id_sources
from external_range_notice_native_method_gate import command_argument, same_path
from notice_native_evidence import verify_native_source_receipts

BASE = Path(__file__).parent
BINARY = '015e910d794e092363047b1598d5773e2c0e1896abec4c3c52e0b6a381197f39'
POLICY = previous.POLICY
ADMISSION = BASE / 'runtime-sheet-id-v132-admission-20261211-578.json'
ADMISSION_SHA256 = '56275f9407ef5204f8957835d0426534eee27b5a347063042ea6096a53bed64a'
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    old = previous.verify_admission()
    assert admission['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert admission['status'] == 'qualified_for_local_production'
    assert admission['purpose'] == 'comparison_runtime_and_private_copy_preparation'
    assert admission['runtime_asset_revision'] == 132
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    stage = bound_document(admission['stage_manifest'], admission['stage_manifest_sha256'])
    qualification = bound_document(admission['qualification_proof'], admission['qualification_proof_sha256'])
    closed = bound_document(admission['qualification_job_receipt'], admission['qualification_job_receipt_sha256'])
    audit = bound_document(admission['package_audit'], admission['package_audit_sha256'])
    diff = bound_document(admission['asset_diff'], admission['asset_diff_sha256'])
    saved = bound_document(admission['saved_witnesses'], admission['saved_witnesses_sha256'])
    assert closed['returncode'] == 0 and closed['job_counters']['active_processes'] == 0
    assert stage['binary_sha256'] == BINARY and stage['runtime'] == admission['runtime']
    assert stage['build']['returncode'] == stage['package_tests']['returncode'] == 0
    assert stage['build']['job_counters']['active_processes'] == 0
    assert stage['package_tests']['job_counters']['active_processes'] == 0
    assert stage['rust_source_identical_to_tested'] is True
    assert digest(stage['source_manifest']) == stage['source_manifest_sha256']
    source_hashes = bound_document(stage['source_manifest'], stage['source_manifest_sha256'])
    assert all(digest(Path(stage['source']) / name) == identity for name, identity in source_hashes.items())
    assert all(digest(Path(stage['runtime']) / name) == identity for name, identity in stage['files'].items())
    assert diff['build_sha256'] == admission['stage_manifest_sha256']
    assert qualification['stage_sha256'] == admission['stage_manifest_sha256']
    assert qualification['baseline_admission_sha256'] == admission['baseline_admission_sha256']
    assert [r['different_regions'] for r in qualification['records']] == [0,0,2,1,3,0,2]
    for key, count in [('workflow_mutations_rejected',105), ('preparation_mutations_rejected',56),
                       ('arithmetic_mutations_rejected',140), ('legacy_date_mutations_rejected',140),
                       ('id_mutations_rejected',322)]:
        assert len(qualification[key]) == count
    assert len(qualification['notice_mutations_rejected']) >= 126
    assert len(qualification['formula_notice_mutations_rejected']) >= 49
    assert all(digest(path) == identity for path, identity in qualification['bindings'].items())
    assert digest(BASE / 'duplicate_sheet_id_native_method_gate.py') == admission['method_gate_sha256']
    assert digest(BASE / 'duplicate_sheet_id_evidence.py') == admission['source_evidence_helper_sha256']
    assert audit['status'] == 'all_private_package_footprints_verified' and len(audit['records']) == 269
    assert saved['status'] == 'actual_integrated_native_saved_witnesses_passed'
    assert [r['different_regions'] for r in saved['records']] == [3,0,2]
    assert old['runtime_asset_revision'] == 131
    return admission


def current_native_method(record):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    receipt = bound_document(record['receipt'], record['receipt_sha256'])
    if BINARY not in set(receipt.get('binary_hashes', {}).values()):
        return previous.current_native_method(record)
    verify_native_source_receipts(record, receipt)
    admission = verify_admission()
    runtime = Path(admission['runtime'])
    command = receipt['native']['command']
    if (not same_path(command_argument(command, '-Binary'), runtime / 'deltasieve.exe')
            or not same_path(command_argument(command, '-File'), runtime / 'office-capture/run-targeted-comparison.ps1')):
        return False
    report = bound_document(record['report'], record['report_sha256'])
    bound_document(Path(record['report']).parent / 'bundle.json', record['bundle_sha256'])
    if not matches_sheet_id_native_method(record, receipt, report,
            binary_sha256=BINARY, capture_policy=POLICY,
            runtime_assets_sha256=admission['stage_manifest_sha256'], runtime_root=admission['runtime']):
        return False
    return verify_sheet_id_sources(record, receipt, report,
                                   admission['stage_manifest'], admission['package_audit'])
