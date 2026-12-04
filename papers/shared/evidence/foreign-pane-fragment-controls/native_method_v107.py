"""Recognize admitted fragment-safe runtime107 and preserve earlier method scopes."""
from pathlib import Path
import native_method_v106 as previous
from paired_native_method_gate import matches_paired_native_method

BASE = Path(__file__).parent
BINARY = '2b6495ccc3ce6106f6974d00319223bbbc47cae25def05329393812135552050'
POLICY = 'targeted-content-grid-v70'
ADMISSION = BASE / 'runtime-taskpane-fragment-v107-admission-1951-20261204.json'
ADMISSION_SHA256 = '37803af9a8b2c6724e38f74bc1b37aa5bbf55dde343438c54b89f4c0ca347f81'
digest = previous.digest
bound_document = previous.bound_document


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
        and qualification['changed_source_files'] == ['excel-shrink-cli/office-capture/CaptureTaskpanePackage.psm1']
        and qualification['package_tests'] == 11
        and qualification['native_workflows'] == 6
        and qualification['decoded_equal_pairs'] == 48
        and qualification['verified_zero_area_observations'] == 1
        and controls['positive_controls'] == 6
        and len(controls['negative_controls_rejected']) == 22
        and digest(BASE / 'paired_native_method_gate.py') == controls['helper_sha256'] == admission['pure_method_gate_sha256']
    ):
        raise ValueError('Fragment runtime source/native/method qualification changed')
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
    return matches_paired_native_method(record, receipt, report,
                                       binary_sha256=BINARY, capture_policy=POLICY)
