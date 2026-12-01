"""Verify native controls, all retained artifacts, and the actual producer binding."""
import hashlib
import importlib.util
import json
import time
from pathlib import Path
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK=Path('G:/deltasieve-work/post-icde2027')
REPO=Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
spec=importlib.util.spec_from_file_location('pixels',BASE/'verify-custom-property-background-v65-native-20261201.py')
pixels=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pixels)
pixels.TARGET_SHEET=None
validator=pixels.verify_manifest()
producer_path=BASE/'runtime-default-row-visibility-producer-v66-20261201.json'
producer=json.loads(producer_path.read_text())
assert pixels.digest(Path(producer['runtime'])/'sheetshrink.exe')==producer['binary_sha256']
core_path=WORK/'row-default-visibility-core-tests-r2-20261201/receipt.json'
core=json.loads(core_path.read_text())
assert core['returncode']==0 and core['job_counters']['active_processes']==0
for filename,identity in core['source_hashes'].items():
    relative=str(Path(filename).relative_to(REPO))
    assert producer['source_hashes'][relative]==identity
for operation in producer['tests_and_build']:
    assert operation['returncode']==0 and operation['job_counters']['active_processes']==0
outputs_path=BASE/'default-row-visibility-v66-actual-output-proof-20261201.json'
outputs=json.loads(outputs_path.read_text())
assert outputs['producer_binary_sha256']==producer['binary_sha256']
assert outputs['producer_manifest_sha256']==pixels.digest(producer_path)
assert outputs['cell_contents_equal_to_prior_producer'] is True
records=[]
for name,index,expected in [
    ('zero-height-row176-unmodified-native-20261201',994002,True),
    ('zero-height-row176-restoration-native-20261201',994001,False),
    ('default-row-visibility-v66-native-20261201',994003,False)]:
    root=WORK/name/f'case-{index:06d}'
    receipt_path=root/'receipt.json'
    receipt=json.loads(receipt_path.read_text())
    for phase in ['native','retention']:
        assert receipt[phase]['returncode']==0
        assert receipt[phase]['job_counters']['active_processes']==0
    assert validator['binary_sha256'] in receipt['binary_hashes'].values()
    assert bool(receipt['differences'])==expected
    for path_key,hash_key in [('original','original_sha256'),('sheetshrink','sheetshrink_sha256')]:
        assert pixels.digest(receipt[path_key])==receipt[hash_key]
    retained=root/'retained'
    bundle_path=pixels.verify_bundle(retained)
    report_path=retained/'report.json'
    report=json.loads(report_path.read_text())
    assert report['capture_policy']=='targeted-content-grid-v65'
    assert report['execution_strategy']=='paired-inplace-rebuild-v1'
    assert report['status']=='completed_with_limitations'
    assert report['check_performance']=='not_requested'
    assert report['workbook_inventory']['complete'] is True
    image_names=set(json.loads(bundle_path.read_text())['images'])
    observations=[]
    cache={}
    for comparison in report['comparisons']:
        assert comparison['left']=='OR' and comparison['right']=='SDR'
        for finding in comparison.get('findings',[])+comparison.get('charts',[]):
            if finding.get('pixels_compared'):
                observations.append(pixels.verify_pixels(retained,finding,image_names,cache))
    assert any(item['pixels_differ'] for item in observations)==expected
    if expected:
        assert any(item['pixels_differ'] and item['sheet']=='IN_Rice' for item in observations)
    if index==994003:
        output=next(item for item in outputs['outputs'] if item['corpus']=='datagov')
        assert receipt['sheetshrink_sha256']==output['candidate_sha256']
        assert Path(receipt['sheetshrink'])==Path(output['candidate'])
    records.append({'index':index,'receipt':str(receipt_path),'receipt_sha256':pixels.digest(receipt_path),
                    'report':str(report_path),'report_sha256':pixels.digest(report_path),
                    'bundle_sha256':pixels.digest(bundle_path),'candidate_sha256':receipt['sheetshrink_sha256'],
                    'original_sha256':receipt['original_sha256'],'differences':receipt['differences'],
                    'independently_checked_pixel_observations':len(observations),
                    'native_and_retention_jobs_empty':True,'all_bundle_files_verified':True,
                    'worksheet_target_observations':[item for item in observations if item['sheet']=='IN_Rice']})
proof={'at':time.time(),'status':'matched_negative_restoration_and_actual_corrected_producer_verified',
       'producer_binary_sha256':producer['binary_sha256'],'producer_manifest_sha256':pixels.digest(producer_path),
       'validator_binary_sha256':validator['binary_sha256'],'core_test_receipt_sha256':pixels.digest(core_path),
       'actual_output_proof_sha256':pixels.digest(outputs_path),'controls':records,'researcher_reviewed':False,
       'scope':'Actual corrected output and matched causal native controls; all retained artifacts and recorded pixels independently checked. No full-corpus completion or researcher review claim.'}
(BASE/'default-row-visibility-v66-native-qualification-proof-20261201.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(proof),flush=True)
