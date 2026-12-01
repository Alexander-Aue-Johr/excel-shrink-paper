"""Continue exact-identity native original controls at verified batch boundaries."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages')
import psutil
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK=Path('G:/deltasieve-work/post-icde2027')
STATE=BASE/'native-com-identity-controller-20261201-state.json'


def state(status, **details):
    value={'status':status,'controller_pid':psutil.Process().pid,
           'controller_started':psutil.Process().create_time(),'updated':time.time(),**details}
    temporary=STATE.with_suffix('.pending')
    temporary.write_text(json.dumps(value,indent=2))
    temporary.replace(STATE)


def run_script(name, *arguments):
    result=subprocess.run([sys.executable,str(BASE/name),*arguments],capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError(name+'\n'+result.stdout[-3000:]+'\n'+result.stderr[-3000:])
    return result.stdout


def wait_for_batch(name):
    path=BASE/(name+'-state.json')
    observed=json.loads(path.read_text())
    owner_pid=observed['controller_pid']
    owner_birth=observed.get('controller_started')
    if owner_birth is None:
        try:
            owner_birth=psutil.Process(owner_pid).create_time()
        except psutil.NoSuchProcess:
            pass
    while owner_birth is not None:
        try:
            owner=psutil.Process(owner_pid)
            if abs(owner.create_time()-owner_birth)>0.01:
                break
            command=owner.cmdline()
            if name not in command or not any(Path(value).name=='run-native-com-identity-batch-20261201.py' for value in command):
                raise RuntimeError('Native original controller ownership changed')
        except psutil.NoSuchProcess:
            break
        state('observing_current_batch',batch=name,owner_pid=owner_pid,owner_birth=owner_birth)
        time.sleep(10)
    terminal=json.loads(path.read_text())
    assert terminal['status']=='attempts_completed','Native controller did not finish normally'
    root=WORK/name
    receipt=json.loads((root/'receipt.json').read_text())
    assert receipt['job_counters']['active_processes']==0,'Owned native job did not close'
    assert not (root/'rebuild/workers/error.json').exists(),'Shared native infrastructure failed'
    preparation=json.loads((root/'rebuild/preparation.json').read_text())
    assert preparation.get('manager_error') is None,'Native pool manager failed'
    workers=root/'rebuild/workers'
    shutdown=json.loads((workers/'status.json').read_text())
    assert shutdown.get('stopped') is True and type(shutdown.get('processes')) is int and shutdown['processes']==0,'Native pool shutdown unconfirmed'
    summary=json.loads((BASE/(name+'-summary.json')).read_text())
    manifest=json.loads((BASE/summary['runtime_manifest']).read_text())
    recovery_runtime=any(key.replace('\\','/')=='crates/excel-automation/src/recovery.rs' for key in manifest['source_hashes'])
    if recovery_runtime:
        import uuid
        for directory in workers.iterdir():
            if not directory.is_dir():
                continue
            try:
                uuid.UUID(directory.name)
            except ValueError:
                continue
            assert (directory/'stopped').is_file(),'Native worker stop acknowledgement missing'
            cleanup=json.loads((directory/'recovery-cleanup.json').read_text())
            assert cleanup.get('status')=='completed','Native recovery cleanup unconfirmed'
    progress=json.loads((root/'rebuild/progress.json').read_text())
    assert progress['queued']==0 and progress['in_flight']==0,'Native batch has unstarted work'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--current',type=int,required=True)
    args=parser.parse_args()
    number=args.current
    while True:
        name=f'identity-com-native-batch{number:04d}-20261201'
        wait_for_batch(name)
        state('qualifying_completed_batch',batch=name)
        run_script('qualify-native-com-identities-20261201.py')
        if number%3==0:
            run_script('qualify-recent-native-20261201.py')
        run_script('build-native-attempt-ledger-20261201.py')
        run_script('build-coverage-matrix-20261201.py')
        if (BASE/'native-com-identity-stop-after-current').exists():
            state('stopped_at_verified_boundary',batch=name)
            return
        summary=json.loads((BASE/(name+'-summary.json')).read_text())
        if summary['unassigned']==0:
            state('all_planned_identity_controls_attempted',batch=name,
                  scope='Individual failures and unresolved native controls remain open in the coverage matrix.')
            return
        number+=1
        run_script('prepare-native-com-identity-batch-20261201.py','--number',str(number),'--count','200')
        name=f'identity-com-native-batch{number:04d}-20261201'
        state('starting_next_batch',batch=name)
        process=subprocess.Popen([sys.executable,str(BASE/'run-native-com-identity-batch-20261201.py'),'--batch',name],
                                 stdout=(BASE/(name+'-controller.log')).open('wb'),stderr=subprocess.STDOUT)
        owner=psutil.Process(process.pid)
        birth=owner.create_time()
        while not (BASE/(name+'-state.json')).exists():
            if process.poll() is not None:
                raise RuntimeError('Native original controller exited before publishing its state')
            if abs(owner.create_time()-birth)>0.01:
                raise RuntimeError('New controller identity changed')
            state('freezing_next_batch_inputs',batch=name,owner_pid=process.pid,owner_birth=birth)
            time.sleep(2)


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        state('requires_investigation',error=str(error))
        raise
