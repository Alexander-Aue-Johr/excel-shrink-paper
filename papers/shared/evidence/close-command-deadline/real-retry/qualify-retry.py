"""Bind the actual retry's native and retained receipts to existing qualification rules."""
import gzip
import hashlib
import importlib.util
import json
import time
from pathlib import Path
from qualify_officejs_declaration_properties import qualify
BASE=Path(__file__).parent
ROOT=Path('G:/deltasieve-work/post-icde2027/case15823-close-v75-retry-167-20261202')

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def write(path,value):
    assert not path.exists()
    path.write_text(json.dumps(value,indent=2),encoding='utf-8')

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    inventory=BASE / 'all-corpus-validation-inventory-column-geometry-v73-staged-20261202.jsonl.gz'
    with gzip.open(inventory,'rt',encoding='utf-8') as stream:
        row=next(row for row in map(json.loads,stream) if row['corpus']=='enron' and row['name']=='7ea6d8446929407a16588f331b960ad54c13c29f7b574558d3bdcfc55cf802a0.xlsx')
    raw_path=ROOT / 'receipt.json'
    raw=read(raw_path)
    authorization_path=ROOT / 'retry-authorization.json'
    authorization=read(authorization_path)
    assert raw['authorization_sha256']==sha(authorization_path)
    assert sha(Path(authorization['failed_receipt']))==authorization['failed_receipt_sha256']
    admission_path=Path(authorization['runtime_admission'])
    assert sha(admission_path)==authorization['runtime_admission_sha256']
    admission=read(admission_path)
    binary=Path(raw['native']['command'][raw['native']['command'].index('-Binary')+1])
    assert binary.resolve()==Path(raw['retention']['command'][0]).resolve()
    assert sha(binary)==admission['binary_sha256']
    assert raw['status']=='completed_native_retry_pending_coverage_qualification'
    for phase in ['native','retention']:
        assert raw[phase]['returncode']==0 and raw[phase]['job_counters']['active_processes']==0
    for field in ['corpus','name','original_sha256','sheetshrink_sha256']:
        assert raw[field]==row[field]==authorization['target'][field]
    for field in ['original','sheetshrink']:
        assert sha(Path(row[field]))==row[field+'_sha256']
    report_path=Path(raw['report'])
    assert report_path.resolve()==(ROOT / 'retained/report.json').resolve()
    assert sha(report_path)==raw['report_sha256']
    audit=load('archive_audit',BASE / 'qualify-archive-evidence-20261201.py')
    report,missing=audit.verify_bundle(report_path)
    assert report['portable_report']['different_regions']==0
    assert report['status']=='completed_with_limitations'
    assert report['workbook_inventory']['original_sha256']==row['original_sha256']
    assert any(comparison.get('left')=='OR' and comparison.get('right')=='SDR' for comparison in report['comparisons'])
    receipt_path=ROOT / 'qualification-receipt.json'
    normalized={'status':'completed_no_differences','corpus':row['corpus'],'name':row['name'],'original_sha256':row['original_sha256'],'sheetshrink_sha256':row['sheetshrink_sha256'],'native':raw['native'],'retention':raw['retention'],'retained_report':str(report_path),'differences':0,'binary_hashes':{'native':admission['binary_sha256'],'retention':admission['binary_sha256']},'provenance':{'kind':'derived_qualification_receipt','source_receipt':str(raw_path),'source_receipt_sha256':sha(raw_path),'retry_authorization':str(authorization_path),'retry_authorization_sha256':sha(authorization_path),'note':'Schema projection of actual closed retry jobs and verified report, not a new execution or replacement of the prior failure.'}}
    write(receipt_path,normalized)
    native={'status':'input_and_bundle_verified','verified_at':time.time(),'corpus':row['corpus'],'name':row['name'],'receipt':str(receipt_path),'receipt_sha256':sha(receipt_path),'report':str(report_path),'report_sha256':sha(report_path),'bundle_sha256':sha(report_path.parent / 'bundle.json'),'original_sha256':row['original_sha256'],'candidate_sha256':row['sheetshrink_sha256'],'capture_policy':report['capture_policy'],'different_regions':0,'rebuilt_comparison_present':True,'unavailable_xml_audits':missing,'researcher_reviewed':False,'cleanup_pending':False,'provenance':normalized['provenance']}
    coverage=load('current_method',BASE / 'build-coverage-matrix-v75-20261202.py')
    assert coverage.current_native_method(native)
    properties=qualify(row,receipt_path,admission_path)
    native_out=BASE / 'qualified-case15823-v75-retry-168-20261202.jsonl.gz'
    property_out=BASE / 'qualified-case15823-v75-properties-168-20261202.jsonl.gz'
    for path,record in [(native_out,native),(property_out,properties)]:
        assert not path.exists()
        with gzip.open(path,'xt',encoding='utf-8') as stream:
            stream.write(json.dumps(record)+'\n')
    proof={'at':time.time(),'status':'exact_input_retry_native_and_property_qualified','inventory_sha256':sha(inventory),'native_ledger':str(native_out),'native_ledger_sha256':sha(native_out),'property_ledger':str(property_out),'property_ledger_sha256':sha(property_out),'runtime_admission_sha256':sha(admission_path),'prior_failed_receipt':authorization['failed_receipt'],'prior_failed_receipt_sha256':authorization['failed_receipt_sha256'],'declaration_names':properties['declaration_names'],'scope':'Existing current-method and native-property verifiers passed on this exact actual retry. The old failure is preserved. No other workbook, missing image, researcher review, or stability duration is inferred.'}
    write(BASE / 'case15823-retry-qualification-proof-168-20261202.json',proof)
    print(json.dumps(proof),flush=True)

if __name__=='__main__':
    main()
