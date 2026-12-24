"""Recognize admitted source-bound Pivot selection preparation and preserve prior methods."""
from pathlib import Path

import native_method_v138 as previous
from chart_dependency_native_evidence_v2 import verify_chart_plan_sources
from invalid_pivot_selection_native_method_gate import matches_pivot_selection_native_method
from pivot_selection_native_evidence import verify_pivot_selection_sources
from external_range_notice_native_method_gate import command_argument, same_path
from notice_native_evidence import verify_native_source_receipts

BASE = Path(__file__).parent
ADMISSION = BASE / 'runtime-pivot-default-layout-v139-admission-20261212-916.json'
ADMISSION_SHA256 = 'aedaad13f9fe18bc9c370cafc25b71c396b4627f4ba1ef377d09a854822a58ce'
BINARY = 'e9340fac9a070490da087f632eefabd96f97ba8f6206a986f5b3545c27dcefdd'
POLICY = previous.POLICY
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    old = previous.verify_admission()
    assert old['runtime_asset_revision'] == 138
    assert admission['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert admission['status'] == 'qualified_for_local_production'
    assert admission['purpose'] == 'comparison_runtime_and_private_copy_preparation'
    assert admission['runtime_asset_revision'] == 139
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    keys = ['stage_manifest', 'source_manifest', 'qualification_proof', 'qualification_job_receipt',
            'package_audit', 'package_audit_receipt', 'private_preparation_receipt',
            'asset_native_audit', 'frozen_helper_test_receipt', 'frozen_helper_audit', 'stage_job_receipt']
    docs = {key: bound_document(admission[key], admission[key + '_sha256']) for key in keys}
    for key in ['qualification_job_receipt', 'package_audit_receipt', 'private_preparation_receipt',
                'frozen_helper_test_receipt', 'stage_job_receipt']:
        assert docs[key]['returncode'] == 0 and docs[key]['job_counters']['active_processes'] == 0
    stage = docs['stage_manifest']
    assert stage['runtime'] == admission['runtime'] and stage['binary_sha256'] == BINARY
    assert stage['baseline_stage_sha256'] == old['stage_manifest_sha256']
    assert stage['baseline_admission_sha256'] == digest(previous.ADMISSION)
    baseline = bound_document(old['stage_manifest'], old['stage_manifest_sha256'])
    assert set(stage['files']) == set(baseline['files'])
    changed = sorted(name for name in stage['files'] if stage['files'][name] != baseline['files'][name])
    assert changed == ['office-capture/DuplicateSheetIdCopies.cs']
    assert stage['source_manifest_sha256'] == admission['source_manifest_sha256']
    assert all(digest(Path(stage['runtime']) / name) == identity for name, identity in stage['files'].items())
    assert all(digest(Path(stage['source']) / name) == identity for name, identity in docs['source_manifest'].items())
    qualified = docs['qualification_proof']
    assert qualified['status'] == 'asset_bound_pivot_selection_workflow_qualified_pending_admission'
    assert qualified['stage_sha256'] == admission['stage_manifest_sha256']
    assert qualified['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert len(qualified['records']) == admission['qualified_control_records'] == 14
    expected_rejections = {'pivot_mutations_rejected': 772, 'chart_mutations_rejected': 152,
                           'id_mutations_rejected': 644, 'formula_notice_mutations_rejected': 98,
                           'workflow_mutations_rejected': 210, 'preparation_mutations_rejected': 112,
                           'notice_mutations_rejected': 252, 'arithmetic_mutations_rejected': 280,
                           'legacy_date_mutations_rejected': 280}
    for key, count in expected_rejections.items():
        assert len(qualified[key]) == count
    for document in [admission, qualified, docs['package_audit'], docs['asset_native_audit']]:
        assert all(digest(path) == identity for path, identity in document['bindings'].items())
    audit = docs['asset_native_audit']
    assert audit['build_sha256'] == admission['stage_manifest_sha256'] and audit['native_controls'] == 14
    assert len(audit['closed_native_retention_receipts']) == 28
    for path, identity in audit['closed_native_retention_receipts'].items():
        receipt = bound_document(path, identity)
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    frozen = docs['frozen_helper_audit']
    assert frozen['stage_sha256'] == admission['stage_manifest_sha256']
    assert frozen['source_files'] == 656 and frozen['runtime_files'] == 258
    assert frozen['fixture_receipt_sha256'] == admission['frozen_helper_test_receipt_sha256']
    assert len(docs['package_audit']['records']) == 26
    return admission


def current_native_method(record):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    receipt = bound_document(record['receipt'], record['receipt_sha256'])
    admission = verify_admission()
    runtime = Path(admission['runtime'])
    command = receipt['native']['command']
    belongs_here = (same_path(command_argument(command, '-Binary'), runtime / 'deltasieve.exe')
                    and same_path(command_argument(command, '-File'), runtime / 'office-capture/run-targeted-comparison.ps1'))
    if not belongs_here:
        return previous.current_native_method(record)
    if BINARY not in set(receipt.get('binary_hashes', {}).values()):
        return False
    verify_native_source_receipts(record, receipt)
    report = bound_document(record['report'], record['report_sha256'])
    bound_document(Path(record['report']).parent / 'bundle.json', record['bundle_sha256'])
    if not matches_pivot_selection_native_method(record, receipt, report, binary_sha256=BINARY,
            capture_policy=POLICY, runtime_assets_sha256=admission['stage_manifest_sha256'], runtime_root=admission['runtime']):
        return False
    return (verify_pivot_selection_sources(record, receipt, report, admission['stage_manifest'], admission['package_audit'])
            and verify_chart_plan_sources(record, receipt, report))
