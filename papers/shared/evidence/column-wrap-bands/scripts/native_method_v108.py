"""Recognize admitted column-aware comparisons while preserving prior method scopes."""
from pathlib import Path
import native_method_v107 as previous
from column_native_method_gate import matches_column_native_method

BASE=Path(__file__).parent
BINARY='972b5f3aa63ded4d4b5152b86d1f1d5959ac431543c207f098342c5002f32fa8'
POLICY='targeted-content-grid-v71'
ADMISSION=BASE/'runtime-column-v108-admission-2105-20261204.json'
ADMISSION_SHA256='c96c38de8266058ed41e3d87eba48cf89529521cd51dde98c2cac2b254c9395b'
digest=previous.digest
bound_document=previous.bound_document


def verify_admission():
    admission=bound_document(ADMISSION,ADMISSION_SHA256)
    build=bound_document(admission['build_manifest'],admission['build_manifest_sha256'])
    qualification=bound_document(admission['qualification_proof'],admission['qualification_proof_sha256'])
    controls=bound_document(admission['method_gate_proof'],admission['method_gate_proof_sha256'])
    baseline=previous.verify_admission()
    baseline_build=bound_document(baseline['build_manifest'],baseline['build_manifest_sha256'])
    if not (
        admission['status']=='qualified_for_local_production'
        and admission['purpose']=='comparison_runtime_only'
        and admission['capture_policy']==POLICY
        and admission['binary_sha256']==build['binary_sha256']==qualification['binary_sha256']==BINARY
        and qualification['rust_targeted_passed']==327
        and len(qualification['records'])==4
        and len(qualification['rejected_fixture_attempts'])==3
        and qualification['actual_method_applications']==1
        and qualification['verified_font_negative_pixels']==4648
        and qualification['wrap_probe_negative_control_accepted'] is False
        and controls['positive_controls']==4
        and len(controls['negative_controls_rejected'])==34
        and digest(BASE/'column_native_method_gate.py')==controls['helper_sha256']==admission['pure_method_gate_sha256']
        and digest(BASE/'paired_native_method_gate.py')==controls['base_helper_sha256']==admission['base_method_gate_sha256']
        and {k:v for k,v in build['files'].items() if k!='deltasieve.exe'}
            == {k:v for k,v in baseline_build['files'].items() if k!='deltasieve.exe'}
    ):
        raise ValueError('Column runtime source/native/method qualification changed')
    for document in [qualification,controls]:
        for path,identity in document['bindings'].items():bound_document(path,identity)
    return admission


def current_native_method(record):
    if record.get('status')!='input_and_bundle_verified':return False
    receipt=bound_document(record['receipt'],record['receipt_sha256'])
    if BINARY not in set(receipt.get('binary_hashes',{}).values()):
        return previous.current_native_method(record)
    verify_admission()
    report=bound_document(record['report'],record['report_sha256'])
    bound_document(Path(record['report']).parent/'bundle.json',record['bundle_sha256'])
    return matches_column_native_method(record,receipt,report,binary_sha256=BINARY,capture_policy=POLICY)
