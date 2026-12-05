"""Recognize qualified contained-merge comparisons and preserve prior methods."""
from pathlib import Path
from chart_warning_native_method_gate import matches_chart_warning_native_method
import native_method_v110 as previous

BASE = Path(__file__).parent
BINARY = '750c469d8eefe34b4442e2ce63ef0a0e7658380ae29c6ac51c4b34aa5e9f7da2'
POLICY = 'targeted-content-grid-v71'
ADMISSION = BASE / 'runtime-contained-merge-v111-admission-2614-20261205.json'
ADMISSION_SHA256 = '8fce78153d5bfba79da909a6024fdbb223310230fa32cae7c2f5e7eff863b1f5'
digest = previous.digest
bound_document = previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    build = bound_document(admission['build_manifest'], admission['build_manifest_sha256'])
    qualification = bound_document(admission['qualification_proof'], admission['qualification_proof_sha256'])
    previous.verify_admission()
    if not (
        admission['status'] == 'qualified_for_local_production'
        and admission['purpose'] == 'comparison_runtime_only'
        and admission['capture_policy'] == POLICY
        and admission['binary_sha256'] == build['binary_sha256'] == qualification['binary_sha256'] == BINARY
        and qualification['status'] == 'five_native_controls_and65_workflow_mutations_qualified'
        and len(qualification['records']) == 5
        and len(qualification['negative_controls_rejected']) == 65
        and qualification['runtime_file_count'] == len(build['files']) == 233
        and qualification['runtime_asset_changes'] == ['deltasieve.exe']
        and digest(BASE / 'chart_warning_native_method_gate.py') == qualification['method_gate_sha256'] == admission['method_gate_sha256']
        and digest(previous.ADMISSION) == qualification['baseline_admission_sha256'] == admission['baseline_admission_sha256']
    ):
        raise ValueError('Contained-merge method qualification changed')
    for path, identity in qualification['bindings'].items():
        if digest(Path(path)) != identity:
            raise ValueError('Contained-merge evidence binding changed')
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
    return matches_chart_warning_native_method(record, receipt, report, binary_sha256=BINARY, capture_policy=POLICY)
