"""Native counterexamples and exact Finance repetition; no automatic method admission."""
import gzip
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import psutil
from native_assignment_release import load_release
BASE=Path(__file__).parent
WORK=Path('G:/deltasieve-work/post-icde2027')
ROOT=WORK / 'solid-tail-native-v78-controls-174-20261202'
RUNTIME=Path('D:/DSV2/runtime-solid-empty-tail-v78-20261202')
POOL=WORK / 'production-v43-20261201/profiles'
BATCH='production-v75-worker1-batch0011-next200-20261201'
OWNER_PID=56372
OWNER_BIRTH=1796228238.7252736
BUILD_PID=39164
BUILD_BIRTH=1796229741.3481941
spec=importlib.util.spec_from_file_location('controls',BASE / 'qualify-close-deadline-v75-native-20261202.py')
controls=importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write(path,value):
    path.write_text(json.dumps(value,indent=2),encoding='utf-8')

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def wait_owner(pid,birth):
    while True:
        try:
            if abs(psutil.Process(pid).create_time()-birth)>.01:
                return
        except psutil.NoSuchProcess:
            return
        time.sleep(2)

def run(command,folder,label,environment,timeout=900):
    controls.m.native.require_resources()
    started=time.time()
    with (folder / (label+'.log')).open('xb') as log:
        with controls.m.native.MemoryJob(controls.m.native.HELPERS,12*1024**3) as job:
            process=job.spawn(command,cwd='D:/DSV2',env=environment,stdout=log,stderr=log)
            psutil.Process(process.pid).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
            while process.poll() is None:
                controls.m.native.require_resources()
                if job.memory_events() or time.time()-started>timeout:
                    job.terminate()
                    raise RuntimeError('Native control reached resource or time guard')
                time.sleep(2)
            counters=controls.m.native.wait_for_owned_job_exit(job,timeout_seconds=15)
    receipt={'command':command,'started':started,'finished':time.time(),'returncode':process.returncode,'job_counters':counters}
    write(folder / (label+'-receipt.json'),receipt)
    return receipt

def compare(label,original,candidate,expected,environment):
    folder=ROOT / label
    folder.mkdir()
    bindings={'original_sha256':sha(original),'candidate_sha256':sha(candidate)}
    output=folder / 'comparison'
    command=['powershell.exe','-STA','-NoProfile','-ExecutionPolicy','Bypass','-File',str(RUNTIME / 'office-capture/run-targeted-comparison.ps1'),'-Binary',str(RUNTIME / 'deltasieve.exe'),'-Original',str(original),'-Default',str(candidate),'-Output',str(output),'-ObservatoryGroup',str(ROOT / 'observatory'),'-OperationTimeoutSeconds','180','-CaptureIdleTimeoutSeconds','600']
    started=time.time()
    native=run(command,folder,'native',environment,1800 if label=='finance-real-input' else 900)
    assert native['returncode']==0 and native['job_counters']['active_processes']==0
    retained=folder / 'retained'
    retention=run([str(RUNTIME / 'deltasieve.exe'),'retain-comparison',str(output),str(retained)],folder,'retention',environment)
    assert retention['returncode']==0 and retention['job_counters']['active_processes']==0
    bundle=read(retained / 'bundle.json')
    for name,identity in {'report.json':bundle['report'],**bundle['images'],**bundle['artifacts']}.items():
        path=(retained / name).resolve()
        assert path.is_relative_to(retained.resolve())
        assert path.stat().st_size==identity['bytes'] and sha(path)==identity['sha256']
    report=read(retained / 'report.json')
    assert report['status']=='completed_with_limitations' and report['capture_policy']=='targeted-content-grid-v68'
    assert report['workbook_inventory']['original_sha256']==bindings['original_sha256']
    differences=report['portable_report']['different_regions']
    captures=report['capture_counts'].get('OR',0)
    if expected=='empty-background':
        assert differences==0 and captures==0,(label,differences,captures)
    elif expected=='visible-change':
        assert differences>0,(label,differences,captures)
    elif expected=='retained-obligation':
        assert captures>0,(label,differences,captures)
    elif expected=='finance':
        assert differences==0 and 0<captures<2317,(label,differences,captures)
    assert bindings=={'original_sha256':sha(original),'candidate_sha256':sha(candidate)}
    result={'label':label,**bindings,'native':native,'retention':retention,'elapsed_native_and_retention_seconds':time.time()-started,'report':str(retained / 'report.json'),'report_sha256':sha(retained / 'report.json'),'different_regions':differences,'captures_per_side':captures,'content_coverage':report['content_coverage'],'timings_ms':report['timings_ms']}
    write(folder / 'receipt.json',result)
    return result

def main():
    ROOT.mkdir()
    (ROOT / 'temp').mkdir()
    (ROOT / 'observatory').mkdir()
    write(ROOT / 'state.json',{'phase':'waiting_for_build_and_static_controls','pid':os.getpid()})
    wait_owner(BUILD_PID,BUILD_BIRTH)
    manifest_path=BASE / 'runtime-solid-empty-tail-v78-20261202.json'
    manifest=read(manifest_path)
    assert manifest['admission_status']=='isolated_solid_empty_tail_native_qualification_pending'
    assert sha(RUNTIME / 'deltasieve.exe')==manifest['binary_sha256']
    assert manifest['capture_policy']=='targeted-content-grid-v68'
    assert all(row['returncode']==0 and row['job_counters']['active_processes']==0 for row in manifest['tests_and_build'])
    inspection=WORK / 'solid-tail-selector-inspection-v78-173-20261202/state.json'
    deadline=time.time()+1200
    while read(inspection)['phase']!='completed':
        if time.time()>deadline:
            raise RuntimeError('Static controls did not finish; no native start')
        time.sleep(2)
    inspected=read(inspection)
    assert len(inspected['results'])==13
    for case in inspected['results']:
        for execution in case['runs']:
            assert execution['receipt']['returncode']==0 and execution['receipt']['job_counters']['active_processes']==0
            assert sha(Path(execution['diagnostic']))==execution['diagnostic_sha256']
    try:
        owner=psutil.Process(OWNER_PID)
        if abs(owner.create_time()-OWNER_BIRTH)<.01:
            marker=WORK / BATCH / 'stop-after-current'
            if not marker.exists():
                marker.write_text('Pause at closed native boundary for isolated policy68 controls; keep all results and queue assignments.\n',encoding='utf-8')
    except psutil.NoSuchProcess:
        pass
    write(ROOT / 'state.json',{'phase':'waiting_for_lane_boundary','pid':os.getpid()})
    wait_owner(OWNER_PID,OWNER_BIRTH)
    state_path=BASE / (BATCH+'-state.json')
    queue_path=BASE / (BATCH+'-queue.jsonl.gz')
    state=read(state_path)
    assert state['status']=='stopped_at_boundary'
    with gzip.open(queue_path,'rt',encoding='utf-8') as stream:
        rows=list(map(json.loads,stream))
    attempted=[row for row in rows if row['queue_index']<state['next_queue_index']]
    remaining=[row for row in rows if row['queue_index']>=state['next_queue_index']]
    assert attempted and remaining
    terminal=WORK / BATCH / f"case-{attempted[-1]['queue_index']:06d}" / 'receipt.json'
    closed=read(terminal)
    assert closed['native']['job_counters']['active_processes']==0
    if closed['status'].startswith('completed_'):
        assert closed['retention']['job_counters']['active_processes']==0
    release=BASE / (BATCH+'-unattempted-release-20261202.json')
    assert not release.exists()
    write(release,{'at':time.time(),'status':'verified_unattempted_assignments_released','batch_directory':str(WORK / BATCH),'queue':str(queue_path),'queue_sha256':sha(queue_path),'state':str(state_path),'state_sha256':sha(state_path),'terminal_receipt':str(terminal),'terminal_receipt_sha256':sha(terminal),'controller_pid':OWNER_PID,'controller_birth':OWNER_BIRTH,'released_rows':remaining,'scope':'Only never-attempted suffix released after normal closed-case boundary and exact owner exit.'})
    load_release(release)
    environment=dict(os.environ,TEMP=str(ROOT / 'temp'),TMP=str(ROOT / 'temp'),EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',EXCEL_SHRINK_CAPTURE_DIR=str(RUNTIME / 'office-capture'),EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(POOL),EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='4')
    fixture=WORK / 'solid-background-tail-fixtures-165-20261202'
    cases=[(kind,fixture / kind / 'original.xlsx',fixture / kind / 'candidate.xlsx',expectation) for kind,expectation in [('same-solid-empty-tail','empty-background'),('same-fill-gridlines-off','empty-background'),('text-in-tail','visible-change'),('formula-in-tail','visible-change'),('different-fill','visible-change'),('border-in-tail','visible-change'),('content-below','visible-change'),('merge-crossing-tail','retained-obligation')]]
    corrected=ROOT / 'cf-visible-fixture'
    corrected.mkdir()
    ET.register_namespace('','http://schemas.openxmlformats.org/spreadsheetml/2006/main')
    source=WORK / 'cf-fill-color-controls-167-20261202/both-colors'
    for variant in ['original','candidate']:
        with zipfile.ZipFile(source / (variant+'.xlsx')) as archive:
            parts={name:archive.read(name) for name in archive.namelist()}
        for name in ['xl/styles.xml','xl/worksheets/sheet1.xml']:
            parts[name]=ET.tostring(ET.fromstring(parts[name]),encoding='utf-8',xml_declaration=True)
        with zipfile.ZipFile(corrected / (variant+'.xlsx'),'x',zipfile.ZIP_DEFLATED) as archive:
            for name,data in parts.items():
                archive.writestr(name,data)
    cases.append(('cf-visible-fill',corrected / 'original.xlsx',corrected / 'candidate.xlsx','visible-change'))
    results=[]
    for label,original,candidate,expected in cases:
        result=compare(label,original,candidate,expected,environment)
        results.append(result)
        write(ROOT / 'state.json',{'phase':'native_controls','pid':os.getpid(),'results':results})
        print(label,result['different_regions'],result['captures_per_side'],flush=True)
    with gzip.open(BASE / 'production-v74-worker2-batch0005-next200-20261201-queue.jsonl.gz','rt',encoding='utf-8') as stream:
        finance=next(row for row in map(json.loads,stream) if row['queue_index']==15882)
    old_receipt=WORK / 'production-v74-worker2-batch0005-next200-20261201/case-015882/receipt.json'
    old=read(old_receipt)
    assert old['status']=='completed_no_differences' and old['native']['job_counters']['active_processes']==0
    for field in ['original_sha256','sheetshrink_sha256']:
        assert old[field]==finance[field]
    result=compare('finance-real-input',Path(finance['original']),Path(finance['sheetshrink']),'finance',environment)
    results.append(result)
    proof={'at':time.time(),'status':'native_controls_completed_pending_method_admission','runtime_manifest':str(manifest_path),'runtime_manifest_sha256':sha(manifest_path),'binary_sha256':manifest['binary_sha256'],'static_controls_state_sha256':sha(inspection),'controls':results,'old_finance_receipt':str(old_receipt),'old_finance_receipt_sha256':sha(old_receipt),'old_finance_total_runner_seconds':old['finished']-old['started'],'scope':'Native positives, visible negatives, merge obligation and exact-input Finance repetition. Prior observations retained. Independent reference evidence exists separately. Native/retention elapsed excludes scratch removal; prior total runner elapsed includes it, so no controlled timing ratio is claimed. No automatic production or48hour stability admission.'}
    write(BASE / 'solid-tail-v78-native-proof-174-20261202.json',proof)
    write(ROOT / 'state.json',{'phase':'controls_completed_pending_admission','pid':os.getpid(),'proof':str(BASE / 'solid-tail-v78-native-proof-174-20261202.json')})
    command=[sys.executable,str(BASE / 'prepare-next-native-batch-v75-20261202.py'),'--worker','1','--sequence','12','--count','200','--pool',str(POOL),'--slots','4','--runtime-version','75','--pending-revision-inventory',str(BASE / 'all-corpus-validation-inventory-column-geometry-v73-staged-20261202.jsonl.gz'),'--prior-coverage',str(BASE / 'coverage-matrix-column-geometry-v73-20261202-r14.jsonl.gz')]
    for path in sorted(BASE.glob('*-unattempted-release-20261202.json')):
        command+=['--released-assignment-proof',str(path)]
    subprocess.run(command,check=True)
    next_script=BASE / 'run-production-v75-worker1-batch0012-next200-20261201.py'
    write(ROOT / 'handoff.json',{'at':time.time(),'next_script':str(next_script),'runtime':'v75 unchanged;78not automatically admitted'})
    raise SystemExit(subprocess.call([sys.executable,str(next_script)]))

if __name__=='__main__':
    main()
