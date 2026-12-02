"""Verify native zero-candidate planning entries after completed v78 method controls."""
import difflib
import gzip
import hashlib
import importlib.util
import json
import os
import time
from pathlib import Path
import psutil
from native_assignment_release import load_release
BASE=Path(__file__).parent
WORK=Path('G:/deltasieve-work/post-icde2027')
ROOT=WORK / 'solid-tail-zero-report-v79-controls-175-r2-20261202'
BATCH='production-v75-worker1-batch0012-next200-20261201'
RUNTIME=Path('D:/DSV2/runtime-solid-empty-tail-v79-20261202')
BUILD_PID=32648
BUILD_BIRTH=1796230609.1689994
spec=importlib.util.spec_from_file_location('native_controls',BASE / 'qualify-solid-tail-native-v78-174-20261202.py')
controls=importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)
controls.ROOT=ROOT
controls.RUNTIME=RUNTIME

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def write(path,value):
    path.write_text(json.dumps(value,indent=2),encoding='utf-8')

def wait_owner(pid,birth):
    while True:
        try:
            if abs(psutil.Process(pid).create_time()-birth)>.01:
                return
        except psutil.NoSuchProcess:
            return
        time.sleep(2)

def main():
    ROOT.mkdir()
    (ROOT / 'temp').mkdir()
    (ROOT / 'observatory').mkdir()
    write(ROOT / 'state.json',{'phase':'waiting_for_build_and_prior_native_proof','pid':os.getpid()})
    wait_owner(BUILD_PID,BUILD_BIRTH)
    manifest_path=BASE / 'runtime-solid-empty-tail-v79-20261202.json'
    manifest=read(manifest_path)
    assert manifest['admission_status']=='isolated_solid_empty_tail_native_qualification_pending'
    assert manifest['capture_policy']=='targeted-content-grid-v68'
    assert sha(RUNTIME / 'deltasieve.exe')==manifest['binary_sha256']
    previous_manifest=read(BASE / 'runtime-solid-empty-tail-v78-20261202.json')
    changed=sorted(Path(name).as_posix() for name in set(previous_manifest['source_hashes'])|set(manifest['source_hashes']) if previous_manifest['source_hashes'].get(name)!=manifest['source_hashes'].get(name))
    assert changed==['excel-shrink-cli/src/regression/targeted_comparison/content_bounds.rs'],changed
    prior_path=BASE / 'solid-tail-v78-native-proof-174-20261202.json'
    while not prior_path.exists():
        owner=psutil.Process(56656)
        assert abs(owner.create_time()-1796230150.6952353)<.01
        time.sleep(2)
    prior=read(prior_path)
    assert prior['status']=='native_controls_completed_pending_method_admission' and len(prior['controls'])==10
    for case in prior['controls']:
        for phase in ['native','retention']:
            assert case[phase]['returncode']==0 and case[phase]['job_counters']['active_processes']==0
        assert sha(Path(case['report']))==case['report_sha256']
    state_path=BASE / (BATCH+'-state.json')
    deadline=time.time()+180
    while not state_path.exists():
        if time.time()>deadline:
            raise RuntimeError('Expected v75 continuation did not start')
        time.sleep(2)
    state=read(state_path)
    assert state['status']=='running',state
    owner=psutil.Process(state['controller_pid'])
    birth=owner.create_time()
    assert abs(birth-state['started'])<1
    assert 'run-'+BATCH+'.py' in ' '.join(owner.cmdline())
    marker=WORK / BATCH / 'stop-after-current'
    if not marker.exists():
        marker.write_text('Pause at closed boundary for native zero-candidate reporting controls; preserve queue.\n',encoding='utf-8')
    write(ROOT / 'state.json',{'phase':'waiting_for_lane_boundary','pid':os.getpid(),'owner_pid':owner.pid,'owner_birth':birth})
    wait_owner(owner.pid,birth)
    state=read(state_path)
    assert state['status']=='stopped_at_boundary'
    queue_path=BASE / (BATCH+'-queue.jsonl.gz')
    with gzip.open(queue_path,'rt',encoding='utf-8') as stream:
        rows=list(map(json.loads,stream))
    attempted=[row for row in rows if row['queue_index']<state['next_queue_index']]
    remaining=[row for row in rows if row['queue_index']>=state['next_queue_index']]
    assert attempted and remaining
    terminal=WORK / BATCH / f"case-{attempted[-1]['queue_index']:06d}" / 'receipt.json'
    receipt=read(terminal)
    assert receipt['native']['job_counters']['active_processes']==0
    if receipt['status'].startswith('completed_'):
        assert receipt['retention']['job_counters']['active_processes']==0
    release=BASE / (BATCH+'-unattempted-release-20261202.json')
    assert not release.exists()
    write(release,{'at':time.time(),'status':'verified_unattempted_assignments_released','batch_directory':str(WORK / BATCH),'queue':str(queue_path),'queue_sha256':sha(queue_path),'state':str(state_path),'state_sha256':sha(state_path),'terminal_receipt':str(terminal),'terminal_receipt_sha256':sha(terminal),'controller_pid':owner.pid,'controller_birth':birth,'released_rows':remaining,'scope':'Only never-attempted suffix released after normal boundary and exact owner exit.'})
    load_release(release)
    environment=dict(os.environ,TEMP=str(ROOT / 'temp'),TMP=str(ROOT / 'temp'),EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',EXCEL_SHRINK_CAPTURE_DIR=str(RUNTIME / 'office-capture'),EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(controls.POOL),EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='4')
    fixture=WORK / 'solid-background-tail-fixtures-165-20261202'
    results=[]
    for kind,expected in [('same-solid-empty-tail','empty-background'),('same-fill-gridlines-off','empty-background'),('text-in-tail','visible-change')]:
        result=controls.compare(kind,fixture / kind / 'original.xlsx',fixture / kind / 'candidate.xlsx',expected,environment)
        coverage=result['content_coverage']
        assert len(coverage)==1 and coverage[0]['sheet']=='Tail'
        if expected=='empty-background':
            entry=coverage[0]
            assert entry['reason']=='solid-empty-background-tail-no-capture-candidate'
            assert entry['solid_empty_row_tail_excluded'] is True
            assert entry['requested_candidates']==entry['selected_capture_regions']==entry['selected_grid_tiles']==0
        else:
            assert coverage[0]['selected_capture_regions']>0
        results.append(result)
        write(ROOT / 'state.json',{'phase':'native_reporting_controls','pid':os.getpid(),'results':results})
        print(kind,result['different_regions'],result['captures_per_side'],flush=True)
    proof={'at':time.time(),'status':'native_zero_candidate_reporting_qualified_pending_combined_admission','runtime_manifest':str(manifest_path),'runtime_manifest_sha256':sha(manifest_path),'binary_sha256':manifest['binary_sha256'],'prior_native_proof':str(prior_path),'prior_native_proof_sha256':sha(prior_path),'changed_source_files':changed,'controller_source':str(Path(__file__)),'controller_source_sha256':sha(Path(__file__)),'controls':results,'scope':'Native zero-candidate planning metadata and a retained visible negative. Previous78controls and real Finance repetition remain separately bound; this is not a new Finance repetition or48hour stability proof. No automatic production admission.'}
    write(BASE / 'solid-tail-v79-zero-report-native-proof-175-20261202.json',proof)
    write(ROOT / 'state.json',{'phase':'controls_completed_pending_admission','pid':os.getpid(),'proof':str(BASE / 'solid-tail-v79-zero-report-native-proof-175-20261202.json')})
    print('Reporting controls complete; next production assignment awaits explicit combined method admission.',flush=True)

if __name__=='__main__':
    main()
