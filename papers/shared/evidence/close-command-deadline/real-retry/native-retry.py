"""Retry one exact close-timeout input after its old queue owner exits."""
import gzip
import hashlib
import importlib.util
import json
import os
import time
from pathlib import Path
import psutil
from native_assignment_release import load_release
BASE = Path(__file__).parent
WORK = Path('G:/deltasieve-work/post-icde2027')
ROOT = WORK / 'case15823-close-v75-retry-167-20261202'
BATCH = 'production-v74-worker2-batch0005-next200-20261201'
RUNTIME = Path('D:/DSV2/runtime-close-deadline-v75-20261202')
POOL = WORK / 'production-v43-20261201/profiles'
PID = 46868
BIRTH = 1796218655.2591224
spec = importlib.util.spec_from_file_location('controls', BASE / 'qualify-close-deadline-v75-native-20261202.py')
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write(path, value):
    path.write_text(json.dumps(value, indent=2), encoding='utf-8')

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    ROOT.mkdir()
    (ROOT / 'temp').mkdir()
    (ROOT / 'observatory').mkdir()
    write(ROOT / 'state.json', {'phase':'waiting_for_closed_owner', 'pid':os.getpid(), 'owner_pid':PID, 'owner_birth':BIRTH})
    while True:
        try:
            if abs(psutil.Process(PID).create_time()-BIRTH) > .01:
                break
        except psutil.NoSuchProcess:
            break
        time.sleep(2)
    state_path = BASE / (BATCH + '-state.json')
    queue_path = BASE / (BATCH + '-queue.jsonl.gz')
    state = read(state_path)
    assert state['status'] == 'stopped_at_boundary'
    with gzip.open(queue_path, 'rt', encoding='utf-8') as stream:
        rows = list(map(json.loads, stream))
    attempted = [row for row in rows if row['queue_index'] < state['next_queue_index']]
    remaining = [row for row in rows if row['queue_index'] >= state['next_queue_index']]
    assert attempted and remaining
    terminal = WORK / BATCH / f"case-{attempted[-1]['queue_index']:06d}" / 'receipt.json'
    receipt = read(terminal)
    assert receipt['native']['job_counters']['active_processes'] == 0
    if receipt['status'].startswith('completed_'):
        assert receipt['retention']['job_counters']['active_processes'] == 0
    release = {'at':time.time(), 'status':'verified_unattempted_assignments_released', 'batch_directory':str(WORK / BATCH), 'queue':str(queue_path), 'queue_sha256':sha(queue_path), 'state':str(state_path), 'state_sha256':sha(state_path), 'terminal_receipt':str(terminal), 'terminal_receipt_sha256':sha(terminal), 'controller_pid':PID, 'controller_birth':BIRTH, 'released_rows':remaining, 'scope':'Only never-attempted suffix released after exact owner exit and closed native job.'}
    release_path = BASE / (BATCH + '-unattempted-release-20261202.json')
    assert not release_path.exists()
    write(release_path, release)
    load_release(release_path)
    target = next(row for row in rows if row['queue_index'] == 15823)
    failed_path = WORK / BATCH / 'case-015823/receipt.json'
    failed = read(failed_path)
    assert failed['status'] == 'incomplete_requires_investigation'
    assert failed['native']['job_counters']['active_processes'] == 0
    failure_text = json.dumps(failed.get('failure', {}))
    assert 'close' in failure_text and '15 seconds' in failure_text, failure_text
    for key in ['corpus', 'name', 'original_sha256', 'sheetshrink_sha256']:
        assert failed[key] == target[key]
    original, candidate = Path(target['original']), Path(target['sheetshrink'])
    assert sha(original) == target['original_sha256']
    assert sha(candidate) == target['sheetshrink_sha256']
    admission_path = BASE / 'runtime-close-deadline-v75-admission-20261202.json'
    admission = read(admission_path)
    assert admission['status'] == 'qualified_for_local_production'
    assert sha(RUNTIME / 'deltasieve.exe') == admission['binary_sha256']
    authorization = {'at':time.time(),'status':'input_bound_close_timeout_retry','target':target,'failed_receipt':str(failed_path),'failed_receipt_sha256':sha(failed_path),'closed_owner_release':str(release_path),'closed_owner_release_sha256':sha(release_path),'runtime_admission':str(admission_path),'runtime_admission_sha256':sha(admission_path),'scope':'A new diagnostic attempt of the exact prior close-timeout input. Preserve prior failure. No shared assignment is released or treated as successful by this authorization.'}
    write(ROOT / 'retry-authorization.json', authorization)
    env = dict(os.environ, TEMP=str(ROOT / 'temp'), TMP=str(ROOT / 'temp'), EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192', EXCEL_SHRINK_CAPTURE_DIR=str(RUNTIME / 'office-capture'), EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(POOL), EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='4')
    output = ROOT / 'comparison'
    command = ['powershell.exe','-STA','-NoProfile','-ExecutionPolicy','Bypass','-File',str(RUNTIME / 'office-capture/run-targeted-comparison.ps1'),'-Binary',str(RUNTIME / 'deltasieve.exe'),'-Original',str(original),'-Default',str(candidate),'-Output',str(output),'-ObservatoryGroup',str(ROOT / 'observatory'),'-OperationTimeoutSeconds','180','-CaptureIdleTimeoutSeconds','600']
    write(ROOT / 'state.json', {'phase':'native_retry','pid':os.getpid(),'authorization':str(ROOT / 'retry-authorization.json')})
    native = controls.run(command, ROOT, 'native', env)
    result = {'at':time.time(),'native':native,'authorization_sha256':sha(ROOT / 'retry-authorization.json'),'corpus':target['corpus'],'name':target['name'],'original_sha256':target['original_sha256'],'sheetshrink_sha256':target['sheetshrink_sha256']}
    assert native['job_counters']['active_processes'] == 0
    if native['returncode'] == 0:
        retained = ROOT / 'retained'
        retention = controls.run([str(RUNTIME / 'deltasieve.exe'),'retain-comparison',str(output),str(retained)],ROOT,'retention',env)
        assert retention['returncode'] == 0 and retention['job_counters']['active_processes'] == 0
        bundle = read(retained / 'bundle.json')
        for name, identity in {'report.json':bundle['report'], **bundle['images'], **bundle['artifacts']}.items():
            path = (retained / name).resolve()
            assert path.is_relative_to(retained.resolve())
            assert path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256']
        report = read(retained / 'report.json')
        result.update(status='completed_native_retry_pending_coverage_qualification',retention=retention,report=str(retained / 'report.json'),report_sha256=sha(retained / 'report.json'),report_status=report['status'],portable_report=report['portable_report'],native_worksheet_inventories=report.get('native_worksheet_inventories'))
    else:
        result.update(status='incomplete_requires_investigation',failure=read(output / 'failure.json') if (output / 'failure.json').exists() else 'See native log')
    assert sha(original) == target['original_sha256'] and sha(candidate) == target['sheetshrink_sha256']
    write(ROOT / 'receipt.json',result)
    write(ROOT / 'state.json',{'phase':'closed','pid':os.getpid(),'receipt':str(ROOT / 'receipt.json'),'status':result['status']})
    print(json.dumps({'status':result['status'],'receipt':str(ROOT / 'receipt.json')}),flush=True)

if __name__ == '__main__':
    main()
