"""Recognize admitted policy70 workflows and preserve earlier method scopes."""
from pathlib import Path
import native_method_taskpane102 as previous
from policy70_method_gate import BINARY, POLICY, matches_policy70_method

BASE = Path(__file__).parent
ADMISSION = BASE / 'runtime-color-scale-v106-admission-1864-20261204.json'
ADMISSION_SHA256 = 'b1ca6389436f79b2bd63faeb18126852556f29996e9cbbe109ce8d88967721e2'
digest = previous.previous.digest
bound_document = previous.previous.bound_document


def verify_admission():
    admission = bound_document(ADMISSION, ADMISSION_SHA256)
    build = bound_document(admission['build_manifest'], admission['build_manifest_sha256'])
    qualification = bound_document(admission['qualification_proof'], admission['qualification_proof_sha256'])
    controls = bound_document(admission['method_gate_proof'], admission['method_gate_proof_sha256'])
    if not (
        admission['status'] == 'qualified_for_local_production'
        and admission['purpose'] == 'comparison_runtime_only'
        and admission['capture_policy'] == POLICY
        and admission['binary_sha256'] == build['binary_sha256'] == qualification['binary_sha256'] == BINARY
        and qualification['passed_selected_tests'] == 91
        and controls['positive_controls'] == 7
        and len(controls['negative_controls_rejected']) == 22
        and digest(BASE / 'policy70_method_gate.py') == controls['helper_sha256'] == admission['pure_method_gate_sha256']
    ):
        raise ValueError('Policy70 source, native or method qualification changed')
    for document in (qualification, controls):
        for path, identity in document['bindings'].items():
            bound_document(path, identity)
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
    return matches_policy70_method(record, receipt, report)
