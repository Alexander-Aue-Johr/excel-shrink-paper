"""Recognize admitted, source-bound unbound-declaration preparation; retain older methods."""

from pathlib import Path

import native_method_v140 as previous
from chart_dependency_native_evidence_v2 import verify_chart_plan_sources
from external_range_notice_native_method_gate import command_argument, same_path
from invalid_pivot_selection_native_method_gate_v2 import matches_pivot_selection_native_method
from notice_native_evidence import verify_native_source_receipts
from pivot_selection_native_evidence_v2 import verify_pivot_selection_sources


BASE = Path(__file__).parent
ADMISSION = BASE / 'runtime-unbound-streaming-v141-admission-20261212-1058.json'
ADMISSION_SHA256 = '583c118b3c7e33e26b6fed49784d3d1ed1fc5821dfd9ace71dbed4a4e79e8042'
BINARY = 'c217b50863afd15148e7b71ef09e9fb2b22d57050694b947b90498c06f987275'
POLICY = previous.POLICY
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    baseline = previous.verify_admission()
    assert baseline['runtime_asset_revision'] == 140
    assert admission['status'] == 'qualified_for_local_production'
    assert admission['purpose'] == 'comparison_runtime_and_private_copy_preparation'
    assert admission['runtime_asset_revision'] == 141
    assert admission['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    documents = {}
    for key in ['stage_manifest', 'source_manifest', 'qualification_proof',
                'qualification_job_receipt', 'package_audit', 'package_audit_receipt',
                'asset_native_audit', 'frozen_helper_test_receipt', 'build_receipt']:
        documents[key] = bound_document(admission[key], admission[key + '_sha256'])
    stage = documents['stage_manifest']
    old_stage = bound_document(baseline['stage_manifest'], baseline['stage_manifest_sha256'])
    assert stage['runtime'] == admission['runtime'] and stage['binary_sha256'] == BINARY
    assert stage['baseline_stage_sha256'] == baseline['stage_manifest_sha256']
    assert stage['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert set(stage['files']) == set(old_stage['files'])
    changed = sorted(name for name in stage['files'] if stage['files'][name] != old_stage['files'][name])
    assert changed == ['deltasieve.exe', 'office-capture/DuplicateSheetIdCopies.cs',
                       'office-capture/resident/Opening.ps1']
    assert all(digest(Path(stage['runtime']) / name) == identity for name, identity in stage['files'].items())
    manifest = documents['source_manifest']
    assert len(manifest) == 657 and len(stage['files']) == 258
    assert stage['source_manifest_sha256'] == admission['source_manifest_sha256']
    assert all(digest(Path(stage['source']) / name) == identity for name, identity in manifest.items())
    qualified = documents['qualification_proof']
    assert qualified['status'] == 'asset_bound_pivot_selection_workflow_qualified_pending_admission'
    assert qualified['stage_sha256'] == admission['stage_manifest_sha256']
    assert qualified['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert len(qualified['records']) == admission['qualified_control_records'] == 20
    expected_rejections = {
        'unbound_mutations_rejected': 48, 'pivot_mutations_rejected': 1036,
        'chart_mutations_rejected': 212, 'id_mutations_rejected': 924,
        'formula_notice_mutations_rejected': 140, 'workflow_mutations_rejected': 300,
        'preparation_mutations_rejected': 160, 'notice_mutations_rejected': 360,
        'arithmetic_mutations_rejected': 400, 'legacy_date_mutations_rejected': 400,
    }
    for key, count in expected_rejections.items():
        assert len(qualified[key]) == count
    failures = qualified['intentional_stress_failures']
    assert len(failures) == 1 and failures[0]['id'] == 'unbound_label'
    for document in [admission, qualified, documents['package_audit'], documents['asset_native_audit']]:
        assert all(digest(path) == identity for path, identity in document['bindings'].items())
    assets = documents['asset_native_audit']
    assert assets['build_sha256'] == admission['stage_manifest_sha256']
    assert assets['native_controls'] == 20
    assert len(assets['closed_native_retention_receipts']) == 40
    assert len(assets['closed_identity_receipts']) == 2
    for path, identity in {**assets['closed_native_retention_receipts'],
                           **assets['closed_identity_receipts']}.items():
        receipt = bound_document(path, identity)
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    for key in ['qualification_job_receipt', 'package_audit_receipt',
                'frozen_helper_test_receipt', 'build_receipt']:
        receipt = documents[key]
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    assert len(documents['package_audit']['records']) == 37
    return admission


def current_native_method(record):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    receipt = bound_document(record['receipt'], record['receipt_sha256'])
    admission = verify_admission()
    runtime = Path(admission['runtime'])
    command = receipt['native']['command']
    belongs_here = (
        same_path(command_argument(command, '-Binary'), runtime / 'deltasieve.exe')
        and same_path(command_argument(command, '-File'), runtime / 'office-capture/run-targeted-comparison.ps1')
    )
    if not belongs_here:
        return previous.current_native_method(record)
    if BINARY not in set(receipt.get('binary_hashes', {}).values()):
        return False
    verify_native_source_receipts(record, receipt)
    report = bound_document(record['report'], record['report_sha256'])
    bound_document(Path(record['report']).parent / 'bundle.json', record['bundle_sha256'])
    if not matches_pivot_selection_native_method(
            record, receipt, report, binary_sha256=BINARY, capture_policy=POLICY,
            runtime_assets_sha256=admission['stage_manifest_sha256'], runtime_root=admission['runtime']):
        return False
    return (
        verify_pivot_selection_sources(record, receipt, report, admission['stage_manifest'], admission['package_audit'])
        and verify_chart_plan_sources(record, receipt, report)
    )
