"""Recognize exact hardened inactive-cache workflows without reclassifying old results."""
import json
from pathlib import Path

import native_method_v164 as previous
from external_range_notice_native_method_gate import command_argument, same_path
from inactive_cache_full_workflow_evidence_v16 import same_json, verify_workflow

BASE = Path(__file__).parent
ADMISSION = BASE / 'runtime-worksheet-reference-v165-admission-20261213-1912.json'
ADMISSION_SHA256 = '393b90ce4a2b5d031d327fdaa2687c7e98e3a3175fca53d4231e338cfa6f5f6e'
BINARY = '7933d60155f1707bd80770bb282e0cc13b5c85784d15cc02bdd72be30430cfc3'
POLICY = previous.POLICY
bound_document = previous.bound_document
digest = previous.digest


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    parent = previous.verify_admission()
    assert admission['status'] == 'qualified_for_local_cache_worksheet_cell_workflows'
    assert admission['runtime_asset_revision'] == 165
    assert admission['runtime_assets_changed'] is True and admission['previous_runtime_revision'] == 164
    assert admission['baseline_admission_sha256'] == digest(previous.ADMISSION)
    assert admission['previous_qualification_hashes'] == sorted(row['qualification_sha256'] for row in parent['records'])
    assert admission['binary_sha256'] == BINARY and admission['capture_policy'] == POLICY
    assert len(admission['records']) == 4
    assert all(digest(path) == sha for path, sha in admission['bindings'].items())
    stage = bound_document(admission['stage_manifest'], admission['stage_manifest_sha256'])
    assert stage['runtime'] == admission['runtime'] and stage['binary_sha256'] == BINARY
    assert stage['binary_sha256'] == previous.BINARY
    assert stage['binary_reused_from_parent'] is True
    assert stage['changed_runtime_assets'] == ['office-capture/UnusedPrintAliases.cs']
    manifest = bound_document(admission['source_manifest'], admission['source_manifest_sha256'])
    assert manifest['source'] == stage['source']
    assert len(manifest['source_hashes']) == 665 and len(stage['files']) == 258
    assert all(digest(Path(stage['source']) / name) == sha for name, sha in manifest['source_hashes'].items())
    assert all(digest(Path(stage['runtime']) / name) == sha for name, sha in stage['files'].items())
    assert len(admission['closed_native_retention_receipts']) == 8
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
    command = opening.get('native', {}).get('command')
    expected_runtime = Path('F:/deltasieve-work/post-icde2027/worksheet-cell-reference-candidate-20261213-1894/runtime')
    if not same_path(command_argument(command, '-Binary'), expected_runtime / 'deltasieve.exe'):
        return previous.current_native_method(record)
    admission = verify_admission()
    if record.get('receipt_sha256') not in {row['qualification_sha256'] for row in admission['records']}:
        return False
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
                           admission['package_audit'], admission['alias_package_audit'],
                           admission['inactive_cache_alias_audit'])
