"""Qualify the isolated close deadline at an owned production-lane boundary."""
import gzip
import hashlib
import importlib.util
import json
import os
import shutil
import time
from pathlib import Path
import psutil
from native_assignment_release import load_release
BASE = Path(__file__).parent
WORK = Path('G:/deltasieve-work/post-icde2027')
BATCH = 'production-v74-worker1-batch0008-next200-20261201'
ROOT = WORK / 'close-deadline-v75-native-controls3-20261202'
RUNTIME = Path('D:/DSV2/runtime-close-deadline-v75-20261202')
OLD = Path('D:/DSV2/runtime-native-worksheet-inventory-v74-20261202')
POOL = WORK / 'production-v43-20261201/profiles'
spec = importlib.util.spec_from_file_location('bounded', BASE / 'run-pfas-resave-before-shrink-20261201.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()
def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2), encoding='utf-8')
def run(command, folder, label, env):
    m.native.require_resources()
    started = time.time()
    with (folder / (label + '.log')).open('xb') as log:
        with m.native.MemoryJob(m.native.HELPERS, 12 * 1024**3) as job:
            process = job.spawn(command, cwd='D:/DSV2', env=env, stdout=log, stderr=log)
            psutil.Process(process.pid).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
            while process.poll() is None:
                m.native.require_resources()
                if job.memory_events() or time.time()-started > 900:
                    job.terminate()
                    raise RuntimeError('Native qualification resource/time guard')
                time.sleep(2)
            counters = m.native.wait_for_owned_job_exit(job, timeout_seconds=15)
    receipt = {'command': command, 'started': started, 'finished': time.time(),
               'returncode': process.returncode, 'job_counters': counters}
    write(folder / (label + '-receipt.json'), receipt)
    return receipt

def main():
    manifest_path = BASE / 'runtime-close-deadline-v75-20261202.json'
    manifest = read(manifest_path)
    assert manifest['admission_status'] == 'isolated_close_deadline_native_qualification_pending'
    assert digest(RUNTIME / 'deltasieve.exe') == manifest['binary_sha256']
    ROOT.mkdir()
    (ROOT / 'temp').mkdir()
    (ROOT / 'observatory').mkdir()
    write(ROOT / 'state.json', {'phase': 'waiting_for_exact_lane_owner_exit', 'pid': os.getpid(),
                               'old_pid': 46920, 'old_birth': 1796220180.9073136})
    while True:
        try:
            owner = psutil.Process(46920)
            if abs(owner.create_time()-1796220180.9073136) >= 0.01:
                break
        except psutil.NoSuchProcess:
            break
        time.sleep(2)
    state_path = BASE / (BATCH + '-state.json')
    queue_path = BASE / (BATCH + '-queue.jsonl.gz')
    state = read(state_path)
    assert state['status'] == 'stopped_at_boundary'
    with gzip.open(queue_path, 'rt', encoding='utf-8') as f:
        rows = list(map(json.loads, f))
    attempted = [r for r in rows if r['queue_index'] < state['next_queue_index']]
    remaining = [r for r in rows if r['queue_index'] >= state['next_queue_index']]
    assert attempted and remaining
    terminal = WORK / BATCH / f"case-{attempted[-1]['queue_index']:06d}" / 'receipt.json'
    receipt = read(terminal)
    assert receipt['native']['job_counters']['active_processes'] == 0
    if receipt['status'].startswith('completed_'):
        assert receipt['retention']['job_counters']['active_processes'] == 0
    release = {'at': time.time(), 'status': 'verified_unattempted_assignments_released',
               'batch_directory': str(WORK / BATCH), 'queue': str(queue_path),
               'queue_sha256': digest(queue_path), 'state': str(state_path),
               'state_sha256': digest(state_path), 'terminal_receipt': str(terminal),
               'terminal_receipt_sha256': digest(terminal), 'controller_pid': 46920,
               'controller_birth': 1796220180.9073136, 'released_rows': remaining,
               'scope': 'Only never-attempted suffix released after normal boundary stop; prior results and failed attempts retained.'}
    release_path = BASE / (BATCH + '-unattempted-release-20261202.json')
    assert not release_path.exists()
    write(release_path, release)
    load_release(release_path)
    # Office assets must be unchanged. Only the executable carries the deadline fix.
    old_assets = {str(p.relative_to(OLD)): digest(p) for p in (OLD / 'office-capture').rglob('*') if p.is_file()}
    assert all(digest(RUNTIME / name) == identity for name, identity in old_assets.items())
    slow = ROOT / 'slow-close-runtime'
    shutil.copytree(RUNTIME, slow)
    script = slow / 'office-capture/targeted-comparison-host.ps1'
    text = script.read_text(encoding='utf-8')
    old_branch = "'close' { Close-TargetedWorkbook $command.lane }"
    assert text.count(old_branch) == 1
    text = text.replace(old_branch, """'close' {
                    if ($command.lane -eq 'SDR') { Start-Sleep -Seconds 16 }
                    Close-TargetedWorkbook $command.lane
                }""")
    script.write_text(text, encoding='utf-8')
    fixture = WORK / 'native-worksheet-inventory-v74-fixtures-20261202/inventory'
    painted = WORK / 'blank-row-style-representative-fixtures-20261202/painted-blank'
    controls = [
        ('old-delayed-close', OLD, slow / 'office-capture', fixture / 'original.xlsx', fixture / 'candidate.xlsx', False, None),
        ('new-delayed-close', RUNTIME, slow / 'office-capture', fixture / 'original.xlsx', fixture / 'candidate.xlsx', True, 0),
        ('new-painted-negative', RUNTIME, RUNTIME / 'office-capture', painted / 'original.xlsx', painted / 'removed-A1.xlsx', True, 1),
    ]
    bindings = {str(p): digest(p) for control in controls for p in control[3:5]}
    results = []
    for label, runtime, assets, original, candidate, success, differences in controls:
        folder = ROOT / label
        folder.mkdir()
        output = folder / 'comparison'
        env = dict(os.environ, TEMP=str(ROOT / 'temp'), TMP=str(ROOT / 'temp'),
                   EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192', EXCEL_SHRINK_CAPTURE_DIR=str(assets),
                   EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(POOL), EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='4')
        command = ['powershell.exe', '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                   str(assets / 'run-targeted-comparison.ps1'), '-Binary', str(runtime / 'deltasieve.exe'),
                   '-Original', str(original), '-Default', str(candidate), '-Output', str(output),
                   '-ObservatoryGroup', str(ROOT / 'observatory'), '-OperationTimeoutSeconds', '60',
                   '-CaptureIdleTimeoutSeconds', '600']
        native = run(command, folder, 'native', env)
        assert native['job_counters']['active_processes'] == 0
        result = {'label': label, 'native': native, 'binary_sha256': digest(runtime / 'deltasieve.exe')}
        if not success:
            failure = read(output / 'failure.json')
            assert native['returncode'] != 0 and 'close' in failure['error'] and '15 seconds' in failure['error']
            result['expected_failure'] = failure
        else:
            assert native['returncode'] == 0
            report = read(output / 'report.json')
            assert report['status'] == 'completed_with_limitations'
            assert report['workbook_inventory']['original_sha256'] == bindings[str(original)]
            if label == 'new-delayed-close':
                assert all(x['inventory']['count'] == 6 for x in report['native_worksheet_inventories'].values())
                timing = [x for x in read(output / 'telemetry.json')['operation_timings'] if x['operation'] == 'close' and x['lane'] == 'SDR']
                assert len(timing) == 1 and timing[0]['elapsed_ms'] >= 16000
                result['delayed_close_timing'] = timing[0]
            retained = folder / 'retained'
            retention = run([str(runtime / 'deltasieve.exe'), 'retain-comparison', str(output), str(retained)], folder, 'retention', env)
            assert retention['returncode'] == 0
            bundle = read(retained / 'bundle.json')
            for name, identity in {'report.json': bundle['report'], **bundle['images'], **bundle['artifacts']}.items():
                p = (retained / name).resolve()
                assert p.is_relative_to(retained.resolve())
                assert p.stat().st_size == identity['bytes'] and digest(p) == identity['sha256']
            report = read(retained / 'report.json')
            assert report['portable_report']['different_regions'] == differences
            result.update(retention=retention, differences=differences, report_sha256=digest(retained / 'report.json'))
        results.append(result)
        write(ROOT / 'state.json', {'phase': 'native_controls', 'completed': results, 'pid': os.getpid()})
        print(label, 'closed', flush=True)
    assert bindings == {path: digest(path) for path in bindings}
    assert digest(RUNTIME / 'deltasieve.exe') == manifest['binary_sha256']
    proof = {'at': time.time(), 'status': 'qualified_close_deadline', 'binary_sha256': manifest['binary_sha256'],
             'build_manifest_sha256': digest(manifest_path), 'input_bindings': bindings,
             'unchanged_office_assets': old_assets, 'delayed_host_script_sha256': digest(script),
             'controls': results, 'released_assignment_proof': str(release_path),
             'scope': 'Native delayed-close counterfactual and painted-cell pixel negative control. Configured deadline remains bounded; exit/profile reuse guards unchanged. Does not certify the failed real case or 48-hour final-configuration stability.'}
    proof_path = BASE / 'close-deadline-v75-native-qualification-proof-20261202.json'
    assert not proof_path.exists()
    write(proof_path, proof)
    admission = {'status': 'qualified_for_local_production', 'at': time.time(),
                 'build_manifest_sha256': digest(manifest_path), 'binary_sha256': manifest['binary_sha256'],
                 'qualification_proof': str(proof_path), 'qualification_proof_sha256': digest(proof_path),
                 'capture_policy': manifest['capture_policy'], 'scope': proof['scope']}
    admission_path = BASE / 'runtime-close-deadline-v75-admission-20261202.json'
    assert not admission_path.exists()
    write(admission_path, admission)
    write(ROOT / 'state.json', {'phase': 'qualified', 'admission': str(admission_path), 'pid': os.getpid()})
    print(json.dumps(admission), flush=True)
if __name__ == '__main__':
    main()
