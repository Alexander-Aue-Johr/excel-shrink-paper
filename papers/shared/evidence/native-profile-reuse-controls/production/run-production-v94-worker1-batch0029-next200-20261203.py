"""Validate the frozen remaining corpus queue, retaining evidence before scratch cleanup."""

import collections

import gzip

import hashlib

import json

import os

import shutil

import sys

import time

from pathlib import Path



sys.path[:0] = [

    'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages',

    'G:/deltasieve-work/bounded-open-save-gotham-20261111/scripts',

]

import psutil

from memory_job import MemoryJob

from run_bounded import available_commit_bytes

from native_job_receipts import OwnedJobExitTimeout, wait_for_owned_job_exit



BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')

ROOT = Path('D:\\DSV2\\recovered-native-20261203\\production-v94-worker1-batch0029-next200-20261203')

BINARY = Path('D:/DSV2/runtime-png-partition-v94-20261203/deltasieve.exe')

RETAINER = Path('D:/DSV2/runtime-png-partition-v94-20261203/deltasieve.exe')

ASSETS = Path('D:/DSV2/runtime-png-partition-v94-20261203/office-capture')

HELPERS = Path('G:/deltasieve-work/bounded-open-save-gotham-20261111/software/helpers')

STATE = BASE / 'production-v94-worker1-batch0029-next200-20261203-state.json'

EXPECTED = json.loads((BASE / 'production-v94-worker1-batch0029-next200-20261203-summary.json').read_text())

assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == EXPECTED['launcher_template_sha256']

assert hashlib.sha256((BASE / 'native_job_receipts.py').read_bytes()).hexdigest() == EXPECTED['launcher_support_sha256']

assert hashlib.sha256((BASE / 'native_scratch_cleanup.py').read_bytes()).hexdigest() == EXPECTED['scratch_cleanup_sha256']

from native_scratch_cleanup import remove_verified_scratch

from native_resource_guard import resident_hit_resource_reserve

assert hashlib.sha256((BASE / 'native_resource_profile_recovery.py').read_bytes()).hexdigest() == EXPECTED['resource_profile_recovery_support_sha256']

from native_resource_profile_recovery import publish_closed_profile_exits

assert hashlib.sha256((BASE / 'native_resource_guard.py').read_bytes()).hexdigest() == EXPECTED['resource_guard_support_sha256']

QUEUE = BASE / 'production-v94-worker1-batch0029-next200-20261203-queue.jsonl.gz'

assert hashlib.sha256(QUEUE.read_bytes()).hexdigest() == EXPECTED['queue_sha256']

runtime_manifest_path = BASE / 'runtime-png-partition-v94-1005-20261203.json'

assert hashlib.sha256(runtime_manifest_path.read_bytes()).hexdigest() == EXPECTED['runtime_manifest_sha256']

admission_path = BASE / 'runtime-png-partition-v94-admission-1011-20261203.json'

assert hashlib.sha256(admission_path.read_bytes()).hexdigest() == EXPECTED['runtime_admission_sha256']

admission = json.loads(admission_path.read_text())

assert admission['status'] == 'qualified_for_local_production'

assert admission['build_manifest_sha256'] == EXPECTED['runtime_manifest_sha256']

assert admission['binary_sha256'] == EXPECTED['runtime_binary_sha256']

assert hashlib.sha256(BINARY.read_bytes()).hexdigest() == EXPECTED['runtime_binary_sha256']

assert ROOT.is_dir() and not any(ROOT.iterdir()), 'Prepared root must be empty'

assert Path('G:\\deltasieve-work\\post-icde2027\\production-v94-worker1-batch0029-next200-20261203').resolve() == ROOT.resolve(), 'Recovery junction target mismatch'

(ROOT / 'observatory').mkdir()

(ROOT / 'temp').mkdir()

counts = collections.Counter()

consecutive_opening_exits = 0

started = time.time()

binary_hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in [BINARY, RETAINER]}

environment = dict(os.environ, EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',

                   EXCEL_SHRINK_CAPTURE_DIR=str(ASSETS),

                   EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY=str(EXPECTED['profile_slot_limit']),

                   EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(Path(EXPECTED['shared_profile_pool'])),

                   TEMP=str(ROOT / 'temp'), TMP=str(ROOT / 'temp'))





def digest(path):

    with path.open('rb') as stream:

        return hashlib.file_digest(stream, 'sha256').hexdigest()





def save_state(value):

    value.update(updated=time.time(), controller_pid=os.getpid(), started=started,

                 counts=dict(counts), total=EXPECTED['total'])

    pending = STATE.with_suffix('.pending')

    pending.write_text(json.dumps(value, indent=2), encoding='utf-8')

    for retry in range(20):

        try:

            pending.replace(STATE)

            return

        except PermissionError:

            time.sleep(0.1 * (retry + 1))

    raise RuntimeError('Cannot publish validation state')





def resources_available():

    return len(list(Path(EXPECTED['shared_profile_pool']).glob('slot-*'))) <= EXPECTED['profile_slot_limit'] and min(psutil.virtual_memory().available, available_commit_bytes()) >= 8 * 1024**3 and all(

        shutil.disk_usage(drive + ':/').free >= reserve * 1024**3

        for drive, reserve in [('C', 3), ('V', 8), ('D', 32), ('E', 16), ('J', 16), ('G', 100)]

    )





def finish_resource_stop(job, process, directory, phase, memory_events, reserves_available):

    owned_processes = []

    for pid in job.process_ids():

        try:

            child = psutil.Process(pid)

            owned_processes.append({'pid': pid, 'birth': child.create_time(), 'name': child.name()})

        except psutil.NoSuchProcess:

            owned_processes.append({'pid': pid, 'exited_during_inspection': True})

    proof = {

        'observed': time.time(),

        'memory_events': memory_events,

        'reserves_available_at_trigger': reserves_available,

        'available_ram_bytes': psutil.virtual_memory().available,

        'available_commit_bytes': available_commit_bytes(),

        'owned_processes': owned_processes,

        'job_counters_at_trigger': job.counters(),

    }

    # A rejected allocation does not lift the hard job limit. Give the surviving

    # launcher a bounded opportunity to write its existing cleanup/lease receipts.

    deadline = time.monotonic() + (15 if memory_events and reserves_available else 0)

    while process.poll() is None and time.monotonic() < deadline and resources_available():

        time.sleep(0.1)

    proof['launcher_exited_during_grace'] = process.poll() is not None

    proof['forced_job_termination'] = False

    try:

        counters = wait_for_owned_job_exit(job, timeout_seconds=2)

    except OwnedJobExitTimeout:

        job.terminate()

        proof['forced_job_termination'] = True

        counters = wait_for_owned_job_exit(job)

    proof.update(finished=time.time(), job_counters_after_cleanup=counters,

                 launcher_returncode=process.poll())

    (directory / f'{phase}-resource-stop.json').write_text(json.dumps(proof, indent=2))

    if phase == 'native':

        recovered = publish_closed_profile_exits(directory, Path(EXPECTED['shared_profile_pool']), directory / f'{phase}-resource-stop.json')

        (directory / 'native-profile-recovery.json').write_text(json.dumps({'certificates': recovered}, indent=2))





def run_command(arguments, directory, phase, index, name):

    with (directory / f'{phase}.log').open('wb') as log:

        with MemoryJob(HELPERS, 12 * 1024**3) as job:

            process = job.spawn(arguments, cwd='D:/DSV2', env=environment, stdout=log, stderr=log)

            native = psutil.Process(process.pid)

            native.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)

            identity = native.create_time()

            while process.poll() is None:

                reserves_available = resources_available()

                memory_events = job.memory_events()

                if not reserves_available or memory_events:

                    finish_resource_stop(job, process, directory, phase, memory_events, reserves_available)

                    raise RuntimeError('Owned attempt reached a resource reserve')

                save_state({'status': 'running', 'phase': phase, 'queue_index': index, 'name': name,

                            'active_pid': process.pid, 'active_started': identity,

                            'case_directory': str(directory)})

                time.sleep(2)

            return {'returncode': process.returncode, 'job_counters': wait_for_owned_job_exit(job)}





def verify_retained(root):

    manifest = json.loads((root / 'bundle.json').read_text(encoding='utf-8'))

    for relative, identity in {'report.json': manifest['report'],

                               **manifest['images'], **manifest.get('artifacts', {})}.items():

        path = root / relative

        assert path.resolve().is_relative_to(root.resolve())

        assert path.stat().st_size == identity['bytes'] and digest(path) == identity['sha256']

    report = json.loads((root / 'report.json').read_text(encoding='utf-8'))

    for transition in report.get('transitions', []):

        if transition.get('changes_file'):

            assert transition['changes_file'] in manifest.get('artifacts', {})

    return report





with gzip.open(QUEUE, 'rt', encoding='utf-8') as queue:

    for line in queue:

        row = json.loads(line)

        index = row['queue_index']

        if (ROOT / 'stop-after-current').exists():

            save_state({'status': 'stopped_at_boundary', 'next_queue_index': index})

            sys.exit(0)

        if not resources_available():

            save_state({'status': 'resource_stopped_at_boundary', 'next_queue_index': index})

            sys.exit(1)

        directory = ROOT / f'case-{index:06}'

        directory.mkdir()

        raw = directory / 'comparison'

        retained = directory / 'retained'

        record = dict(row, started=time.time(), directory=str(directory), binary_hashes=binary_hashes)

        try:

            record['original_sha256'] = digest(Path(row['original']))

            record['sheetshrink_sha256'] = digest(Path(row['sheetshrink']))

            assert record['original_sha256'] == row['original_sha256'], 'Frozen original changed'

            assert record['sheetshrink_sha256'] == row['sheetshrink_sha256'], 'Audited candidate changed'

            arguments = ['powershell.exe', '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass',

                         '-File', str(ASSETS / 'run-targeted-comparison.ps1'), '-Binary', str(BINARY),

                         '-Original', row['original'], '-Default', row['sheetshrink'], '-Output', str(raw),

                         '-ObservatoryGroup', str(ROOT / 'observatory'),

                         '-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600']

            record['native'] = run_command(arguments, directory, 'native', index, row['name'])

            if record['native']['returncode'] != 0:

                raise RuntimeError('Native comparison failed; inspect native.log and comparison/failure.json')

            report = json.loads((raw / 'report.json').read_text(encoding='utf-8'))

            assert report['status'] == 'completed_with_limitations'

            assert digest(raw / 'original.before-save.xlsx') == record['original_sha256']

            assert digest(raw / 'default.before-save.xlsx') == record['sheetshrink_sha256']

            assert report['workbook_inventory']['original_sha256'] == record['original_sha256']

            record['retention'] = run_command([str(RETAINER), 'retain-comparison', str(raw), str(retained)],

                                              directory, 'retention', index, row['name'])

            if record['retention']['returncode'] != 0:

                raise RuntimeError('Retention failed; raw evidence preserved')

            retained_report = verify_retained(retained)

            differences = retained_report['portable_report']['different_regions']

            record.update(status='completed_with_findings' if differences else 'completed_no_differences',

                          differences=differences, retained_report=str(retained / 'report.json'),

                          capture_counts=report['capture_counts'], researcher_reviewed=False)

            # Keep compact phase totals before removing a successful case's scratch data.

            telemetry_path = raw / 'telemetry.json'

            if telemetry_path.exists():

                telemetry = json.loads(telemetry_path.read_text(encoding='utf-8'))

                record['performance_observation'] = {

                    'run_id': telemetry['run_id'],

                    'started_at': telemetry['started_at'],

                    'updated_at': telemetry['updated_at'],

                    'finished_at': telemetry.get('finished_at'),

                    'status': telemetry['status'],

                    'operation_timings': telemetry['operation_timings'],

                    'telemetry_sha256': digest(telemetry_path),

                    'scope': 'Aggregate operation times can overlap across lanes; they are not additive wall time or a visual verdict.',

                }

            else:

                record['performance_telemetry_unavailable'] = True

            if differences == 0:

                # Only this verified, completed case's disposable subtree is removed.

                resolved = raw.resolve()

                assert resolved.parent == directory.resolve() and resolved.name == 'comparison'

                assert resolved.is_relative_to(ROOT.resolve()) and not raw.is_symlink()

                try:

                    remove_verified_scratch(raw, directory, ROOT)

                    record['scratch_removed_after_verified_retention'] = True

                except OSError as cleanup_error:

                    record['cleanup_pending'] = True

                    record['cleanup_error'] = str(cleanup_error)



        except Exception as error:

            record.update(status='incomplete_requires_investigation', error=str(error))

            if isinstance(error, OwnedJobExitTimeout):

                record['infrastructure_stopped'] = True

            if 'resource reserve' in str(error):

                record['resource_stopped'] = True

        failure_path = raw / 'failure.json'

        if failure_path.exists():

            record['failure'] = json.loads(failure_path.read_text(encoding='utf-8'))

        if resident_hit_resource_reserve(record.get('failure', {})):

            record['resource_stopped'] = True

        if 'TASKPANE_CONTEXT_CHANGED' in record.get('failure', {}).get('error', ''):

            record['infrastructure_stopped'] = True

        record['finished'] = time.time()

        counts[record['status']] += 1

        pending = directory / 'receipt.pending'

        pending.write_text(json.dumps(record, indent=2), encoding='utf-8')

        pending.replace(directory / 'receipt.json')

        print(json.dumps({'queue_index': index, 'name': row['name'], 'status': record['status'],

                          'seconds': record['finished'] - record['started']}), flush=True)

        opening_exit = 'resident exited during opening' in record.get('failure', {}).get('error', '')

        consecutive_opening_exits = consecutive_opening_exits + 1 if opening_exit else 0

        if consecutive_opening_exits >= 2:

            save_state({'status': 'infrastructure_stopped_repeated_opening_exit', 'last_queue_index': index})

            sys.exit(1)

        if record.get('infrastructure_stopped') or record.get('failure', {}).get('stop_queue'):

            save_state({'status': 'infrastructure_stopped', 'last_queue_index': index})

            sys.exit(1)

        if record.get('resource_stopped'):

            save_state({'status': 'resource_stopped', 'last_queue_index': index})

            sys.exit(1)

save_state({'status': 'attempts_completed'})

