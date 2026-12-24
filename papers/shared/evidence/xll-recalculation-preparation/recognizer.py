"""Recognize admitted private XLL preparation without relaxing native workflow checks."""
from pathlib import Path

import native_method_v120 as previous
from xll_hint_native_method_gate import matches_xll_hint_native_method

BASE = Path(__file__).parent
BINARY = 'b6e4959437e9445f793d9a1ad7f9dc85df262c6ec0ac9db809c08c931ef4b67d'
POLICY = 'targeted-content-grid-v74'
ADMISSION = BASE / 'runtime-xll-hints-v122-admission-4588-20261208.json'
ADMISSION_SHA256 = 'a3c03813760e19d2906dcee4cdbd8f215dfda74eff475bffd127ba49289df54a'
ASSET_CHANGES = {
    'deltasieve.exe', 'office-capture/CaptureWorkbook.cs',
    'office-capture/resident/Opening.ps1', 'office-capture/TargetedPerformanceCache.psm1',
}
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    build = bound_document(admission['build_manifest'], admission['build_manifest_sha256'])
    qualification = bound_document(admission['qualification_proof'], admission['qualification_proof_sha256'])
    execution = bound_document(admission['qualification_job_receipt'], admission['qualification_job_receipt_sha256'])
    baseline = previous.verify_admission()
    old_build = bound_document(baseline['build_manifest'], baseline['build_manifest_sha256'])
    candidate_build = bound_document(build['candidate_build_proof'], build['candidate_build_proof_sha256'])
    tests = bound_document(candidate_build['tests_proof'], candidate_build['tests_proof_sha256'])
    stage = bound_document(build['source_manifest'], build['source_manifest_sha256'])
    expected = {
        'private-diagnostic-context-actual_xll_current-4584-20261208': 0,
        'private-diagnostic-context-equal-4585-20261208': 0,
        'private-diagnostic-context-visible_value_negative-4585-20261208': 1,
        'private-diagnostic-context-xll_cache_poison-4585-20261208': 0,
    }
    changes = {name for name in build['files'] if build['files'][name] != old_build['files'].get(name)}
    if not (
        admission['status'] == 'qualified_for_local_production'
        and admission['purpose'] == 'comparison_runtime_only'
        and admission['capture_policy'] == qualification['capture_policy'] == POLICY
        and admission['binary_sha256'] == build['binary_sha256'] == qualification['binary_sha256'] == BINARY
        and qualification['status'] == 'four_native_controls_and92_mutations_verified_pending_admission'
        and len(qualification['records']) == 4
        and {r['qualification_label']: r['different_regions'] for r in qualification['records']} == expected
        and len(qualification['negative_controls_rejected']) == 60
        and len(qualification['preparation_mutations_rejected']) == 32
        and set(build['files']) == set(old_build['files'])
        and len(build['files']) == 233 and changes == ASSET_CHANGES
        and execution['returncode'] == 0 and execution['job_counters']['active_processes'] == 0
        and digest(BASE / 'xll_hint_native_method_gate.py') == admission['method_gate_sha256']
        and digest(previous.ADMISSION) == qualification['baseline_admission_sha256'] == admission['baseline_admission_sha256']
        and tests['rust_tests_executed'] == 2 and len(tests['results']) == 3
        and tests['stage_sha256'] == candidate_build['stage_sha256'] == build['source_manifest_sha256']
        and all(r['returncode'] == 0 and r['job_counters']['active_processes'] == 0 for r in tests['results'])
        and candidate_build['result']['returncode'] == 0
        and candidate_build['result']['job_counters']['active_processes'] == 0
    ):
        raise ValueError('XLL hint preparation qualification changed')
    rejected = qualification['negative_controls_rejected']
    rejected_preparation = qualification['preparation_mutations_rejected']
    if (len({r['mutation'] for r in rejected}) != 15
            or len({(r['case'], r['mutation']) for r in rejected}) != 60
            or len({r['mutation'] for r in rejected_preparation}) != 8
            or len({(r['case'], r['mutation']) for r in rejected_preparation}) != 32):
        raise ValueError('XLL workflow/preparation mutation coverage changed')
    for path, identity in qualification['bindings'].items():
        if digest(Path(path)) != identity:
            raise ValueError('XLL native evidence binding changed')
    for name, identity in stage['source_hashes'].items():
        if digest(Path(stage['source']) / name) != identity:
            raise ValueError('XLL candidate source changed')
    for name, identity in build['files'].items():
        if digest(Path(build['runtime']) / name) != identity:
            raise ValueError('XLL runtime asset changed')
    return admission


def current_native_method(record):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    receipt = bound_document(record['receipt'], record['receipt_sha256'])
    if BINARY not in set(receipt.get('binary_hashes', {}).values()):
        return previous.current_native_method(record)
    verify_admission()
    report = bound_document(record['report'], record['report_sha256'])
    bound_document(Path(record['report']).parent / 'bundle.json', record['bundle_sha256'])
    return matches_xll_hint_native_method(record, receipt, report, binary_sha256=BINARY, capture_policy=POLICY)
