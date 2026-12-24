"""Recognize admitted closed-package final-flag preparation and native workflow."""
from pathlib import Path
import native_method_v126 as previous
from marked_final_native_method_gate import matches_marked_final_native_method
BASE=Path(__file__).parent
BINARY='c89f9b1595fdedecd931d4c74f4212cd3200c1231fdd695671286886962c4333'
POLICY='targeted-content-grid-v79'
ADMISSION=BASE/'runtime-marked-final-v127-admission-20261211-262.json'
ADMISSION_SHA256='c219f2aa5e5a7c04527d04c10f43272ebf351cd4216bf62a47d6826451c8200c'
digest=previous.digest
bound_document=previous.bound_document


def verify_admission():
    admission=bound_document(ADMISSION,ADMISSION_SHA256)
    old=previous.verify_admission()
    assert digest(previous.ADMISSION)==admission['baseline_admission_sha256']
    build=bound_document(admission['build_manifest'],admission['build_manifest_sha256'])
    qualification=bound_document(admission['qualification_proof'],admission['qualification_proof_sha256'])
    execution=bound_document(admission['qualification_job_receipt'],admission['qualification_job_receipt_sha256'])
    prototype=bound_document(admission['prototype_inspection'],admission['prototype_inspection_sha256'])
    assert admission['status']=='qualified_for_local_production' and admission['purpose']=='comparison_runtime_only'
    assert admission['capture_policy']==qualification['capture_policy']==POLICY
    assert admission['binary_sha256']==build['binary_sha256']==qualification['binary_sha256']==BINARY
    assert execution['returncode']==0 and execution['job_counters']['active_processes']==0
    assert [r['different_regions'] for r in qualification['records']]==[0,0,1,2,1,0,2]
    for key,count in [('negative_controls_rejected',105),('preparation_mutations_rejected',56),('group_workflow_mutations_rejected',8),('direct_chart_mutations_rejected',104),('marked_final_mutations_rejected',494)]:
        assert len(qualification[key])==count
    assert digest(BASE/'marked_final_native_method_gate.py')==admission['method_gate_sha256']
    for path,identity in qualification['bindings'].items():
        assert digest(Path(path))==identity
    stage_path=BASE/'marked-final-method-stage-20261211-253.json'
    stage=bound_document(stage_path,build['source_manifest_sha256'])
    assert all(digest(Path(stage['source'])/name)==identity for name,identity in stage['source_hashes'].items())
    assert all(digest(Path(build['runtime'])/name)==identity for name,identity in build['files'].items())
    assert len(build['results'])==5 and build['results'][3]['tests_executed']==4
    assert all(r['returncode']==0 and r['job_counters']['active_processes']==0 for r in build['results']+[build['build']])
    for path,identity in prototype['source_hashes'].items():
        assert stage['source_hashes']['excel-shrink-cli/office-capture/'+Path(path).name]==identity
    prior=bound_document(old['build_manifest'],old['build_manifest_sha256'])
    assert set(prior['files']).issubset(build['files'])
    assert set(build['files'])-set(prior['files'])=={
        'office-capture/ClosedWorkbookFormula.cs','office-capture/ClosedWorksheetFormulas.cs','office-capture/MarkedFinalCopies.cs',
        'office-capture/tests/closed-workbook-formula.tests.ps1','office-capture/tests/closed-worksheet-formulas.tests.ps1','office-capture/tests/marked-final-copies.tests.ps1'}
    assert {name for name in prior['files'] if build['files'][name]!=prior['files'][name]}=={
        'deltasieve.exe','office-capture/resident.ps1','office-capture/resident/Opening.ps1','office-capture/TargetedPerformanceCache.psm1'}
    return admission


def current_native_method(record):
    if record.get('status')!='input_and_bundle_verified':
        return False
    receipt=bound_document(record['receipt'],record['receipt_sha256'])
    if BINARY not in set(receipt.get('binary_hashes',{}).values()):
        return previous.current_native_method(record)
    verify_admission()
    report=bound_document(record['report'],record['report_sha256'])
    bound_document(Path(record['report']).parent/'bundle.json',record['bundle_sha256'])
    return matches_marked_final_native_method(record,receipt,report,binary_sha256=BINARY,capture_policy=POLICY)
