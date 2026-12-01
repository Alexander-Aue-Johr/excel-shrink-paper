"""Crash only an owned Rust child; require durable cleanup before reusing its two profiles."""
from pathlib import Path
import gzip, hashlib, importlib.util, json, os, time
BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec = importlib.util.spec_from_file_location('bounded', BASE / 'run-pfas-resave-before-shrink-20261201.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ROOT = Path('G:/deltasieve-work/post-icde2027/profile-capacity-v58-native-fault-20261201-r3')
MANIFEST = BASE / 'runtime-profile-capacity-v58-20261201.json'
manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
binary = Path(manifest['runtime']) / 'deltasieve.exe'
assets = Path(manifest['runtime']) / 'office-capture'
assert m.native.digest(binary) == manifest['binary_sha256']
assert manifest['admission_status'] == 'isolated_profile_capacity_native_fault_qualification_pending'
with gzip.open(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt', encoding='utf-8') as stream:
    rows = [r for r in map(json.loads, stream) if r['name'] == 'Congress Run Taxa Data Final_81a3feb23ce5.xlsx']
assert len(rows) == 1
row = rows[0]
assert m.native.digest(Path(row['original'])) == row['original_sha256']
assert m.native.digest(Path(row['sheetshrink'])) == row['sheetshrink_sha256']
assert not ROOT.exists(); ROOT.mkdir(); (ROOT / 'temp').mkdir(); (ROOT / 'observatory').mkdir()
pool = ROOT / 'profiles'
environment = dict(os.environ, EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(pool), EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='2', EXCEL_SHRINK_CAPTURE_DIR=str(assets), EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192', TEMP=str(ROOT / 'temp'), TMP=str(ROOT / 'temp'))
proof = dict(started=time.time(), binary_sha256=manifest['binary_sha256'], manifest_sha256=m.native.digest(MANIFEST), scope='Isolated forced Rust-child exit under a live launcher, followed by the same input pair and profile root; not a 48-hour stability proof.', attempts=[])
def save():
    p = BASE / 'profile-capacity-v58-native-fault-20261201-r3-proof.json'
    p.write_text(json.dumps(proof, indent=2), encoding='utf-8')
for attempt in ('fault', 'recovery'):
    output = ROOT / attempt
    command = ['powershell.exe', '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(assets / 'run-targeted-comparison.ps1'), '-Binary', str(binary), '-Original', row['original'], '-Default', row['sheetshrink'], '-Output', str(output), '-ObservatoryGroup', str(ROOT / 'observatory'), '-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600']
    started = time.time(); killed = None
    m.native.require_resources()
    with (ROOT / (attempt + '.log')).open('wb') as log:
        with m.native.MemoryJob(m.native.HELPERS, 12 * 1024**3) as job:
            process = job.spawn(command, cwd='D:/DSV2', env=environment, stdout=log, stderr=log)
            launcher = m.psutil.Process(process.pid); launcher_birth = launcher.create_time()
            launcher.nice(m.psutil.BELOW_NORMAL_PRIORITY_CLASS)
            while process.poll() is None:
                m.native.require_resources()
                if job.memory_events() or time.time() - started > 900:
                    job.terminate(); raise RuntimeError('Fault control exceeded its resource or time budget')
                slots = sorted(pool.glob('slot-*'))
                assert len(slots) <= 2, 'Allocator exceeded actual two-lane capacity'
                if attempt == 'fault' and killed is None and len(slots) == 2:
                    try:
                        markers = [json.loads((slot / 'in-use').read_text()) for slot in slots]
                        owners = {marker['owner_pid'] for marker in markers}
                        if len(owners) == 1:
                            owner_pid = owners.pop()
                            child = m.psutil.Process(owner_pid)
                            expected_births = {marker['owner_started_ms'] for marker in markers}
                            owned_ids = set(job.process_ids())
                            excel = [p for p in child.children(recursive=True) if p.name().lower() == 'excel.exe']
                            if owner_pid in owned_ids and len(excel) >= 2:
                                assert child.exe().lower() == str(binary).lower()
                                assert len(expected_births) == 1 and abs(child.create_time() * 1000 - next(iter(expected_births))) < 20
                                assert launcher.is_running() and launcher.create_time() == launcher_birth
                                killed = dict(pid=owner_pid, birth=child.create_time(), markers=markers, slots=list(map(str, slots)), owned_excel=[dict(pid=p.pid, birth=p.create_time()) for p in excel])
                                child.kill()
                                proof['forced_rust_child_exit'] = killed; save()
                    except (FileNotFoundError, json.JSONDecodeError, KeyError, m.psutil.NoSuchProcess):
                        pass
                time.sleep(0.2)
            counters = m.native.wait_for_owned_job_exit(job, timeout_seconds=30)
    record = dict(attempt=attempt, launcher_pid=process.pid, launcher_birth=launcher_birth, returncode=process.returncode, seconds=time.time()-started, job_counters=counters)
    proof['attempts'].append(record); save()
    assert counters['active_processes'] == 0
    if attempt == 'fault':
        assert killed is not None, 'Control completed before a verified fault was injected'
        assert process.returncode != 0
        receipts = list(output.glob('owned-job-exit-*.json'))
        exact = []
        for path in receipts:
            receipt = json.loads(path.read_text(encoding='utf-8-sig'))
            if receipt.get('owner_pid') == killed['pid'] and receipt.get('owner_started_ms') == killed['markers'][0]['owner_started_ms']:
                exact.append((path, receipt))
        assert len(exact) == 1 and exact[0][1]['whole_job_exit_confirmed'] is True
        certified = exact[0][1]['profile_leases']
        assert {x['lease_id'] for x in certified} == {x['lease_id'] for x in killed['markers']}
        record['durable_exit_receipt'] = str(exact[0][0]); record['durable_exit_sha256'] = m.native.digest(exact[0][0])
    else:
        assert process.returncode == 0
        report = json.loads((output / 'report.json').read_text(encoding='utf-8'))
        assert report['status'] == 'completed_with_limitations'
        assert report['findings'] == []
        findings = [finding for comparison in report['comparisons'] for finding in comparison['findings']]
        assert findings and all(f['pixels_compared'] and not any(f.get(key,False) for key in ('pixels_differ','geometry_differs','rendering_differs','blank_margin_ignored','capture_extent_ignored','empty_geometry_ignored')) for f in findings)
        assert sorted(map(str, pool.glob('slot-*'))) == proof['forced_rust_child_exit']['slots']
        assert not list(pool.glob('slot-*/in-use')), 'Recovery did not release its profiles'
        record['report_sha256'] = m.native.digest(output / 'report.json')
        record['capture_counts'] = report['capture_counts']
    save()
proof.update(status='fault_and_same_pool_recovery_passed', finished=time.time()); save()
print(json.dumps(proof), flush=True)
