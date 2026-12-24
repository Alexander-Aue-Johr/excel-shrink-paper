"""Recognize three exact typed-ID workflows and preserve previously qualified methods."""
import json
from pathlib import Path
import native_method_v173_dispatch_v2 as previous
from external_range_notice_native_method_gate import command_argument, same_path
from inactive_cache_full_workflow_evidence_v20 import same_json, verify_workflow
from native_method_v171 import matches_observation_context
from startup_worksheet_source_evidence_v1 import verify_startup_sources
from typed_id_metadata_source_evidence_v1 import verify_typed_metadata
BASE=Path(__file__).parent
ADMISSION=BASE/'runtime-typed-id-v174-admission-20261213-2355.json'
ADMISSION_SHA256='3a0fc00c64cd1cd6ba7eb1e4d21e129964507376aa9e12f0f5b58cd5ea4844a6'
BINARY=previous.BINARY
RUNTIME=Path('F:/deltasieve-work/post-icde2027/typed-id-metadata-runtime-candidate-20261213-2344/runtime')
POLICY=previous.POLICY
bound_document=previous.bound_document
digest=previous.digest

def verify_admission():
    admission=bound_document(ADMISSION,ADMISSION_SHA256)
    parent=previous.verify_admission()
    assert admission['status']=='qualified_for_exact_typed_id_workflows'
    assert admission['runtime_asset_revision']==174 and admission['previous_runtime_revision']==173
    assert admission['baseline_admission_sha256']==digest(previous.ADMISSION)
    assert admission['previous_qualification_hashes']==sorted(r['qualification_sha256'] for r in parent['records'])
    assert admission['binary_sha256']==BINARY and same_path(admission['runtime'],RUNTIME)
    assert admission['producer_runtime_admitted'] is False and admission['coverage_credit'] is False
    assert len(admission['records'])==3
    assert all(digest(path)==identity for path,identity in admission['bindings'].items())
    stage=bound_document(admission['stage_manifest'],admission['stage_manifest_sha256'])
    source=bound_document(admission['source_manifest'],admission['source_manifest_sha256'])
    baseline=bound_document(parent['stage_manifest'],parent['stage_manifest_sha256'])
    baseline_source=bound_document(parent['source_manifest'],parent['source_manifest_sha256'])
    native_stage=bound_document(stage['native_stage'],stage['native_stage_sha256'])
    assert stage['files']==native_stage['files'] and same_path(stage['runtime'],native_stage['runtime'])
    assert same_path(stage['runtime'],RUNTIME) and source['source']==stage['source']
    assert len(stage['files'])==273 and len(source['source_hashes'])==690
    assert set(stage['files'])==set(baseline['files'])
    assert {n for n in stage['files'] if stage['files'][n]!=baseline['files'][n]}=={'office-capture/DuplicateSheetIdCopies.cs'}
    assert set(source['source_hashes'])==set(baseline_source['source_hashes'])
    assert {n for n in source['source_hashes'] if source['source_hashes'][n]!=baseline_source['source_hashes'][n]}=={
        'excel-shrink-cli/office-capture/DuplicateSheetIdCopies.cs',
        'excel-shrink-cli/office-capture/tests/duplicate-sheet-id-copies.tests.ps1'}
    assert all(digest(RUNTIME/n)==h for n,h in stage['files'].items())
    assert all(digest(Path(stage['source'])/n)==h for n,h in source['source_hashes'].items())
    assert stage['release_receipt']==parent['actual_release_receipt']
    release=json.loads(Path(stage['release_receipt']).read_bytes())
    assert release['returncode']==0 and release['job_counters']['active_processes']==0
    assert len(admission['closed_native_retention_receipts'])==6
    for path,identity in admission['closed_native_retention_receipts'].items():
        value=bound_document(path,identity)
        assert value['returncode']==0 and value['job_counters']['active_processes']==0
    typed=bound_document(admission['typed_source_proof'],admission['typed_source_proof_sha256'])
    assert len(typed['witnesses'])==6 and len(typed['rejected'])==12
    assert all(digest(path)==identity for path,identity in typed['bindings'].items())
    for witness in typed['witnesses']:
        assert same_json(verify_typed_metadata(witness['source'],witness['source_sha256']),witness)
    return admission

def current_native_method(record):
    if record.get('status')!='input_and_bundle_verified':
        return False
    qualification=bound_document(record['receipt'],record['receipt_sha256'])
    command=qualification.get('opening_workflow',{}).get('native',{}).get('command')
    if not same_path(command_argument(command,'-Binary'),RUNTIME/'deltasieve.exe'):
        return previous.current_native_method(record)
    admission=verify_admission()
    if record['receipt_sha256'] not in {r['qualification_sha256'] for r in admission['records']}:
        return False
    if not same_path(command_argument(command,'-File'),RUNTIME/'office-capture/run-targeted-comparison.ps1'):
        return False
    raw=qualification.get('raw_record',{})
    if not same_path(raw.get('report'),record.get('report')):
        return False
    fields=['status','report_sha256','bundle_sha256','original_sha256','candidate_sha256','capture_policy',
            'different_regions','unavailable_xml_audits','rebuilt_comparison_present']
    if any(not same_json(raw.get(key),record.get(key)) for key in fields):
        return False
    report=bound_document(record['report'],record['report_sha256'])
    if not matches_observation_context(record,report):
        return False
    if verify_workflow(qualification,admission['stage_manifest'],admission['package_audit'],
                       admission['alias_package_audit'],admission['inactive_cache_alias_audit']) is not True:
        return False
    witnesses=verify_startup_sources(Path(record['report']).parent.parent,report,
                                     qualification['opening_record'],command)
    return type(witnesses) is list and len(witnesses)==2 and {r['lane'] for r in witnesses}=={'O','SD'}
