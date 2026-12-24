"""Recognize source-bound deterministic chart decisions while retaining prior methods."""
from pathlib import Path

import native_method_v134 as previous
from chart_dependency_native_evidence_v2 import verify_chart_plan_sources
from duplicate_sheet_id_native_method_gate import matches_sheet_id_native_method
from duplicate_sheet_id_evidence import verify_sheet_id_sources
from external_range_notice_native_method_gate import command_argument, same_path
from notice_native_evidence import verify_native_source_receipts

BASE = Path(__file__).parent
BINARY = 'a26d043be063cad7778642137336010da8dfc345be2427c9621cfd229911c137'
POLICY = previous.POLICY
ADMISSION = BASE / 'runtime-chart-dependency-v137-admission-20261211-751.json'
ADMISSION_SHA256 = '411c924144727f95702dd29ee94a4d84df50d2660578124b1eae21067fe02327'
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    old = previous.verify_admission()
    assert old['runtime_asset_revision'] == 134
    assert admission['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert admission['status'] == 'qualified_for_local_production'
    assert admission['purpose'] == 'comparison_runtime_and_private_copy_preparation'
    assert admission['runtime_asset_revision'] == 137
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    keys = ['stage_manifest', 'qualification_proof', 'qualification_job_receipt',
            'package_audit', 'package_audit_receipt', 'private_preparation_receipt',
            'asset_diff', 'native_audit', 'native_parent_receipt', 'unit_tests',
            'retained_diagnostic', 'source_manifest']
    docs = {key: bound_document(admission[key], admission[key + '_sha256']) for key in keys}
    for key in ['qualification_job_receipt', 'package_audit_receipt',
                'private_preparation_receipt', 'native_parent_receipt']:
        assert docs[key]['returncode'] == 0 and docs[key]['job_counters']['active_processes'] == 0
    stage = docs['stage_manifest']
    assert stage['runtime'] == admission['runtime'] and stage['binary_sha256'] == BINARY
    assert stage['build']['returncode'] == 0 and stage['build']['job_counters']['active_processes'] == 0
    baseline = bound_document(old['stage_manifest'], old['stage_manifest_sha256'])
    assert stage['baseline_stage_sha256'] == old['stage_manifest_sha256']
    assert set(stage['files']) == set(baseline['files'])
    assert [name for name in stage['files'] if stage['files'][name] != baseline['files'][name]] == ['deltasieve.exe']
    assert all(digest(Path(stage['runtime']) / name) == identity for name, identity in stage['files'].items())
    assert stage['source_manifest_sha256'] == admission['source_manifest_sha256']
    assert all(digest(Path(stage['source']) / name) == identity for name, identity in docs['source_manifest'].items())
    assert docs['asset_diff']['build_sha256'] == admission['stage_manifest_sha256']
    assert docs['asset_diff']['changed_assets'] == ['deltasieve.exe']
    tests = docs['unit_tests']
    assert tests['result']['returncode'] == 0 and tests['result']['job_counters']['active_processes'] == 0
    assert bound_document(tests['source_manifest'], tests['source_manifest_sha256']) == docs['source_manifest']
    assert docs['retained_diagnostic']['result']['returncode'] == 0
    audit = docs['package_audit']
    assert audit['status'] == 'all_private_package_footprints_verified'
    assert len({row['source_sha256'] for row in audit['records']}) == len(audit['records']) == 26
    qualification = docs['qualification_proof']
    assert qualification['stage_sha256'] == admission['stage_manifest_sha256']
    assert qualification['baseline_admission_sha256'] == admission['baseline_admission_sha256']
    assert [row['different_regions'] for row in qualification['records']] == [0,0,2,1,3,0,2,0,0,0,0,0,0,0]
    for key, count in [('workflow_mutations_rejected',210), ('preparation_mutations_rejected',112),
                       ('arithmetic_mutations_rejected',280), ('legacy_date_mutations_rejected',280),
                       ('id_mutations_rejected',644), ('chart_mutations_rejected',166)]:
        assert len(qualification[key]) == count
    assert len(qualification['notice_mutations_rejected']) >= 252
    assert len(qualification['formula_notice_mutations_rejected']) >= 98
    for document in [qualification, audit, docs['native_audit']]:
        assert all(digest(path) == identity for path, identity in document['bindings'].items())
    assert docs['native_audit']['status'] == 'all_15_native_controls_and_inputs_verified_not_admitted'
    assert len(docs['native_audit']['records']) == 15
    assert digest(BASE / 'chart_dependency_native_evidence_v2.py') == admission['method_gate_sha256']
    assert digest(BASE / 'duplicate_sheet_id_evidence.py') == admission['source_evidence_helper_sha256']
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
    if not matches_sheet_id_native_method(record, receipt, report, binary_sha256=BINARY,
            capture_policy=POLICY, runtime_assets_sha256=admission['stage_manifest_sha256'], runtime_root=admission['runtime']):
        return False
    return (verify_sheet_id_sources(record, receipt, report, admission['stage_manifest'], admission['package_audit'])
            and verify_chart_plan_sources(record, receipt, report))
