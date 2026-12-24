"""Recognize explicit worksheet views while retaining raw corpus identities."""
import json
from pathlib import Path

import native_method_v147 as previous
from external_range_notice_native_method_gate import command_argument, same_path
from worksheet_view_full_workflow_evidence_v2 import same_json, verify_workflow

BASE = Path(__file__).parent
ADMISSION = BASE / 'runtime-worksheet-view-v148-admission-20261212-1411.json'
ADMISSION_SHA256 = 'e2f55b087a974a393c74e73980299530443ae51e71f9f51b5564907011332e59'
BINARY = 'fdccf5633d0bdf907283352e7955a9b865a1262d3d2146ed5e0d98390948da28'
POLICY = previous.POLICY
bound_document = previous.bound_document
digest = previous.digest


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    previous.verify_admission()
    assert admission['status'] == 'qualified_for_local_explicit_observation_views'
    assert admission['runtime_asset_revision'] == 148
    assert admission['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    assert len(admission['records']) == 5
    assert all(digest(path) == sha for path, sha in admission['bindings'].items())
    stage = bound_document(admission['stage_manifest'], admission['stage_manifest_sha256'])
    assert stage['runtime'] == admission['runtime'] and stage['binary_sha256'] == BINARY
    manifest = bound_document(admission['source_manifest'], admission['source_manifest_sha256'])
    assert len(manifest) == 665 and len(stage['files']) == 258
    assert all(digest(Path(stage['source']) / name) == sha for name, sha in manifest.items())
    assert all(digest(Path(stage['runtime']) / name) == sha for name, sha in stage['files'].items())
    assert len(admission['closed_native_retention_receipts']) == 10
    for path, sha in admission['closed_native_retention_receipts'].items():
        receipt = bound_document(path, sha)
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    return admission


def matches_observation_context(record, report):
    view = report.get('observation_view')
    if view is None:
        return record.get('observation_context') is None
    expected = {'version': 1, 'policy': view['policy'], 'worksheet': view['worksheet'],
                'stored_visibility': view['stored_visibility'], 'request_sha256': view['request_sha256']}
    return same_json(record.get('observation_context'), expected)


def current_native_method(record):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    qualification = bound_document(record['receipt'], record['receipt_sha256'])
    opening = qualification.get('opening_workflow', {})
    if BINARY not in set(opening.get('binary_hashes', {}).values()):
        return previous.current_native_method(record)
    admission = verify_admission()
    runtime = Path(admission['runtime'])
    command = opening.get('native', {}).get('command')
    if not (same_path(command_argument(command, '-Binary'), runtime / 'deltasieve.exe')
            and same_path(command_argument(command, '-File'), runtime / 'office-capture/run-targeted-comparison.ps1')):
        return False
    raw = qualification.get('raw_record', {})
    if not same_path(raw.get('report'), record.get('report')):
        return False
    fields = ['status', 'report_sha256', 'bundle_sha256', 'original_sha256', 'candidate_sha256',
              'capture_policy', 'different_regions', 'unavailable_xml_audits', 'rebuilt_comparison_present']
    if any(not same_json(raw.get(key), record.get(key)) for key in fields):
        return False
    report = bound_document(record['report'], record['report_sha256'])
    if not matches_observation_context(record, report):
        return False
    return verify_workflow(qualification, admission['stage_manifest'],
                           admission['package_audit'], admission['alias_package_audit'])
