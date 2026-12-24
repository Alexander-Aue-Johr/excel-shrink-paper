"""Paced native lifecycle soak with immutable controls and bounded owned jobs.

This produces stability evidence, never corpus coverage or researcher reviews.
One comparison runs at a time; the other comparison capacity remains available.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time
import shutil

import psutil
from bounded_health_read_v1 import read_health

from native_resource_profile_recovery_v2 import publish_closed_profile_exits
from lifecycle_control_outcome_v1 import control_outcome

BASE = Path(__file__).parent
POOL = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')
HEALTH = Path('I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_state(root, value):
    from atomic_handoff_state import write_json_atomic
    write_json_atomic(root / 'state.json', value)


def choose_cycle_root(preferred):
    # Keep evidence margins above the other controllers' floors. G requires
    # extra headroom because its profile pool and bulk scratch are shared.
    if preferred.drive.upper() != 'D:':
        raise ValueError('Distributed evidence soak requires D as its preferred root')
    candidates = [(preferred, 4.5)]
    for drive, floor in [('F', 4.5), ('J', 4.5), ('I', 4.5), ('E', 4.5),
                         ('V', 6.5), ('C', 8.75), ('G', 9.5)]:
        path = Path(drive + ':/deltasieve-work/post-icde2027')
        if path != preferred:
            candidates.append((path, floor))
    admitted = []
    for path, floor in candidates:
        if not path.is_dir() or path.is_symlink() or path.is_junction():
            continue
        headroom = shutil.disk_usage(path).free - int(floor * 2**30)
        if headroom >= 32 * 2**20:
            admitted.append((headroom, str(path), path))
    if not admitted:
        raise RuntimeError('No evidence volume has a safe cycle budget')
    return max(admitted)[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    parser.add_argument('--prefix', required=True)
    parser.add_argument('--work-root', default='D:/deltasieve-work/post-icde2027')
    parser.add_argument('--hours', type=float, default=48)
    parser.add_argument('--interval', type=float, default=300)
    parser.add_argument('--cycles', type=int)
    args = parser.parse_args()
    root = Path(args.root)
    assert root.is_absolute() and not root.exists()
    assert args.prefix.isalnum() and len(args.prefix) <= 8
    assert args.hours > 0 and args.interval >= 0
    work_root = Path(args.work_root)
    assert work_root.is_absolute() and work_root.is_dir()
    assert not work_root.is_symlink() and not work_root.is_junction()
    root.mkdir()
    state = {'status': 'preflight', 'pid': os.getpid(),
             'birth': psutil.Process().create_time(), 'started': time.time(),
             'completed': 0, 'retained_bytes': 0, 'coverage_credit': False,
             'source_sha256': digest(__file__), 'hours_requested': args.hours,
             'interval_seconds': args.interval, 'work_root': str(work_root.resolve()), 'mode': 'paced_single_comparison_lifecycle_soak'}
    write_state(root, state)
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    psutil.Process().ionice(psutil.IOPRIO_VERYLOW)
    try:
        import native_method_v175 as admitted
        admission = admitted.verify_admission()
        assert admission['runtime_asset_revision'] == 175
        stage_path = BASE / 'chartsheet-checkable-runtime-candidate-20261213-2388.json'
        stage = json.loads(stage_path.read_bytes())
        entry_path = BASE / 'chartsheet-checkable-private-native-20261213-2381.json'
        entry = json.loads(entry_path.read_bytes())
        assert entry['stage_sha256'] == stage['native_stage_sha256']
        assert {row['id'] for row in entry['results']} == {'ae9146a5'}
        for row in entry['results']:
            report_path = Path(row['report'])
            assert digest(report_path) == row['report_sha256']
            for path, key in [(report_path.parent.parent / 'native-control.receipt.json', 'native_receipt_sha256'),
                              (report_path.parent.parent / 'retention/native-control.receipt.json', 'retention_receipt_sha256')]:
                receipt = json.loads(path.read_bytes())
                assert digest(path) == row[key]
                assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
        runtime = Path(stage['runtime'])
        assert all(digest(runtime / name) == value for name, value in stage['files'].items())
        source_manifest = json.loads(Path(stage['source_manifest']).read_bytes())
        assert all(digest(Path(stage['source']) / name) == value for name, value in source_manifest['source_hashes'].items())
        parent_stage_sha256 = digest(stage_path)
        stage_path = BASE / 'registration-sibling-runtime-candidate-20261214-3314.json'
        stage = json.loads(stage_path.read_bytes())
        assert stage['status'] == 'private_candidate_pending_native_qualification'
        runtime = Path(stage['runtime'])
        assert all(digest(runtime / name) == identity for name, identity in stage['files'].items())
        build_path = Path(stage['build_proof'])
        assert digest(build_path) == stage['build_proof_sha256']
        build = json.loads(build_path.read_bytes())
        assert all(digest(Path(build['source']) / name) == identity for name, identity in build['source_hashes'].items())
        assert all(digest(Path(path)) == identity for path, identity in stage['source_overlay'].items())
        closure_path = BASE / 'registration-real-excel-abort-closure-20261214-3326.json'
        closure = json.loads(closure_path.read_bytes())
        assert closure['status'] == 'owned_excel_webview_job_and_registry_closure_verified'
        assert all(digest(Path(path)) == identity for path, identity in closure['bindings'].items())
        controls_path = BASE / 'external-registration-guard-adapter-controls-20261214-3267.json'
        controls = json.loads(controls_path.read_bytes())
        assert digest(controls_path) == stage['registry_guard_controls_sha256']
        assert all(digest(Path(path)) == identity for path, identity in controls['bindings'].items())
        for sibling_path in (Path(stage['sibling_positive_proof']), Path(stage['sibling_negative_proof'])):
            sibling = json.loads(sibling_path.read_bytes())
            assert all(digest(Path(path)) == identity for path, identity in sibling['bindings'].items())
            if 'unexpectedly_accepted' in sibling:
                assert len(sibling['records']) == 19 and not sibling['unexpectedly_accepted']
            for name in ('TargetedExternalRegistrationRecovery.psm1', 'TargetedResidentCleanup.psm1'):
                assert digest(sibling_path.parent / 'source' / name) == digest(runtime / 'office-capture' / name)
        state['parent_runtime_stage_sha256'] = parent_stage_sha256
        state['runtime_scope'] = 'Frozen current registration-sibling3314 lifecycle qualification; no corpus coverage or general production admission.'
        state['runtime_asset_revision'] = stage['runtime_asset_revision']
        state['evidence_root_policy'] = 'Per-cycle headroom across D/F/J/I/E/V/C/G; G evidence floor9.5GiB above shared bulk8.5GiB. Native floors C8.375/G9.5/V6.125/other4.125 GiB, with earlier per-cycle headroom selection. No interrupted hours reused.'
        state['runtime_stage_sha256'] = digest(stage_path)
        source_inputs = BASE / 'chart-owned-shapes-native-inputs-20261211-738.json'
        source_cases = json.loads(source_inputs.read_bytes())['cases']
        selected = ['id_raw', 'idb_value', 'cdr_01a5d07b5604']
        cases = [dict(next(c for c in source_cases if c['id'] == key)) for key in selected]
        # A true byte-identity control supplies the negative oracle. The real
        # corpus chart case has no deterministic pixel-equality expectation.
        cases[0].update(id='identity_input', candidate=cases[0]['original'],
                        candidate_sha256=cases[0]['original_sha256'], expect_difference=False)
        assert cases[1]['expect_difference'] is True
        assert cases[2]['expect_difference'] is None
        guard_binding = json.loads((BASE / 'native-control-guard-file-job-qualification-3475-20261206.json').read_bytes())
        guard_source = Path(guard_binding['source'])
        assert all(digest(guard_source / name) == identity
                   for name, identity in guard_binding['source_hashes'].items())
        guard = load('soak_guard', BASE / 'native_control_guard_registration_v1.py')
        native = load('soak_native', BASE / 'bounded-file-experiment-1315-20261203.py').native
        native.RESERVES = [(drive, 8.375 if drive == 'C' else 9.5 if drive == 'G' else 6.125 if drive == 'V' else 4.125)
                           for drive in ['C', 'G', 'I', 'E', 'F', 'D', 'J', 'V', 'R']]
        import resource_reserve_guard_v1 as resource_guard
        native.require_resources = lambda: resource_guard.require_resources(native.RESERVES, native.available_commit_bytes, root)

        registration = load('soak_registration', BASE / 'external_registration_recovery_v1.py')

        def restore_registrations(case_root, stop_path):
            return registration.restore_closed_case_registrations(
                case_root, stop_path, native=native,
                module=runtime / 'office-capture/TargetedExternalRegistrationRecovery.psm1',
                launcher=runtime / 'office-capture/run-targeted-comparison.ps1',
            )
        quarantine = {slot: (POOL / slot / 'in-use').read_bytes()
                      for slot in ['slot-002', 'slot-003']}
        os.environ.update(
            EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',
            EXCEL_SHRINK_CAPTURE_DIR=str(runtime / 'office-capture'),
            EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='6',
            EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(POOL),
        )
        sample_clock = [0.0]

        def healthy():
            resources = native.require_resources()
            health = read_health(HEALTH)
            assert time.time() - health['timestamp'] < 20
            assert not health['wsl_pids'] and not health['action']
            assert health['sustained_pressure_seconds'] < 30
            assert abs(psutil.Process(health['watcher_pid']).create_time() - health['watcher_birth']) < .01
            assert all((POOL / slot / 'in-use').read_bytes() == value
                       for slot, value in quarantine.items())
            if time.monotonic() - sample_clock[0] >= 30:
                sample_clock[0] = time.monotonic()
                processes = []
                for process in [psutil.Process()] + psutil.Process().children(recursive=True):
                    try:
                        processes.append({'pid': process.pid, 'birth': process.create_time(),
                                          'name': process.name(), 'handles': process.num_handles(),
                                          'rss': process.memory_info().rss,
                                          'private_bytes': process.memory_info().private})
                    except psutil.NoSuchProcess:
                        continue
                sample = {'at': time.time(), 'completed': state['completed'],
                          'processes': processes, 'health': health, 'reserve_snapshot': resources,
                          'slots': {p.name: (p / 'in-use').exists()
                                    for p in POOL.glob('slot-*') if p.is_dir()}}
                assert len(sample['slots']) == 6
                with (root / 'resource-samples.jsonl').open('a', encoding='utf-8') as stream:
                    stream.write(json.dumps(sample) + '\n')

        healthy()
        binding = {'health_reader_sha256': digest(BASE / 'bounded_health_read_v1.py'), 'resource_guard_sha256': digest(BASE / 'resource_reserve_guard_v1.py'), 'baseline_admission_sha256': digest(admitted.ADMISSION), 'private_entry_proof_sha256': digest(entry_path),
                   'stage_sha256': digest(stage_path), 'parent_stage_sha256': parent_stage_sha256, 'registration_closure_sha256': digest(closure_path),
                   'input_manifest_sha256': digest(source_inputs), 'cases': cases, 'control_oracle_sha256': digest(BASE / 'lifecycle_control_outcome_v1.py'),
                   'guard_binding_sha256': digest(BASE / 'native-control-guard-file-job-qualification-3475-20261206.json'),
                   'quarantine_sha256': {k: hashlib.sha256(v).hexdigest() for k, v in quarantine.items()},
                   'scope': 'Paced48h observation only after actual elapsed time. Exact-identity negative and injected-value positive remain hard oracles; unassigned corpus chart findings are retained for visual review. No corpus coverage, harmlessness verdict or browser-process reuse claim.'}
        guard.publish_json(root / 'binding.json', binding)
        state.update(status='running', observation_started=time.time(), observation_started_monotonic=time.monotonic())
        write_state(root, state)
        archive = load('soak_archive', BASE / 'qualify-archive-evidence-20261201.py')
        seen_runtime_ids = set()
        while time.monotonic() - state['observation_started_monotonic'] < args.hours * 3600:
            if args.cycles is not None and state['completed'] >= args.cycles:
                break
            if (root / 'stop-after-current').exists():
                state['status'] = 'stopped_at_requested_boundary'
                break
            healthy()
            startup_reserves = list(native.RESERVES)
            resource_guard.require_resources(startup_reserves, native.available_commit_bytes, root)
            # Existing profile leases remain the cross-process exclusion boundary.
            # Wait rather than intentionally over-admitting a third comparison.
            while True:
                active = []
                for process in psutil.process_iter(['name', 'cmdline']):
                    if ((process.info['name'] or '').lower() == 'deltasieve.exe'
                            and {'targeted-compare', 'reference-compare'}.intersection(process.info['cmdline'] or [])):
                        active.append(process.pid)
                if len(active) < 2:
                    break
                healthy()
                time.sleep(5)
            # Keep one native-comparison slot available for unresolved corpus work.
            case = cases[state['completed'] % len(cases)]
            for role in ['original', 'candidate']:
                assert digest(case[role]) == case[role + '_sha256']
            cycle_root = choose_cycle_root(work_root)
            case_root = cycle_root / (args.prefix + str(state['completed']).zfill(5))
            assert not case_root.exists()
            case_root.mkdir()
            (case_root / 'temp').mkdir()
            (case_root / 'observatory').mkdir()
            guard.publish_json(case_root / 'start-binding.json', {'case': case, 'soak_binding_sha256': digest(root / 'binding.json')})
            command = ['C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe',
                       '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                       str(runtime / 'office-capture/run-targeted-comparison.ps1'),
                       '-Binary', str(runtime / 'deltasieve.exe'),
                       '-Original', case['original'], '-Default', case['candidate'],
                       '-Output', str(case_root / 'comparison'),
                       '-ObservatoryGroup', str(case_root / 'observatory'),
                       '-ChartCaptureMode', 'deterministic', '-OperationTimeoutSeconds', '180',
                       '-CaptureIdleTimeoutSeconds', '600']
            started = time.time()
            cycle_started_monotonic = time.monotonic()
            receipt = guard.run_control(command, case_root, native=native,
                                        profile_pool=POOL, publish_profile_exits=publish_closed_profile_exits,
                                        require_healthy_desktop=healthy, timeout_seconds=900, restore_closed_registrations=restore_registrations)
            assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
            retention = case_root / 'retention'
            retention.mkdir()
            (retention / 'temp').mkdir()
            retained = case_root / 'retained'
            receipt = guard.run_control([str(runtime / 'deltasieve.exe'), 'retain-comparison',
                                         str(case_root / 'comparison'), str(retained)],
                                        retention, native=native, profile_pool=POOL,
                                        publish_profile_exits=publish_closed_profile_exits,
                                        require_healthy_desktop=healthy, restore_closed_registrations=restore_registrations)
            assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
            report, missing = archive.verify_bundle(retained / 'report.json')
            assert not missing and report['capture_policy'] == 'targeted-content-grid-v79'
            differences = report['portable_report']['different_regions']
            outcome = control_outcome(case, differences)
            for role in ['original', 'candidate']:
                assert digest(case[role]) == case[role + '_sha256']
            sessions = []
            for metrics_path in (case_root / 'comparison').glob('resident-*/session/metrics.json'):
                metrics = json.loads(metrics_path.read_bytes())
                client = metrics['clients']['one']
                assert metrics['profile_job_exit_confirmed'] is True
                assert client['process_alive'] is False and client['closed'] is True
                profile = Path(client['webview2_user_data_folder'])
                assert profile.parent.parent.resolve() == POOL.resolve()
                assert profile.parent.name not in quarantine
                run_id = client['runtime']['run_id']
                document_id = client['runtime']['document_id']
                for identifier in [run_id, document_id]:
                    assert isinstance(identifier, str) and identifier
                    assert identifier not in seen_runtime_ids
                    seen_runtime_ids.add(identifier)
                sessions.append({'pid': client['pid'], 'profile': str(profile),
                                 'run_id': run_id, 'document_id': document_id,
                                 'metrics_sha256': digest(metrics_path),
                                 'whole_job_exit_confirmed': True})
            expected_sessions = 1 if case['original_sha256'] == case['candidate_sha256'] else 2
            assert len(sessions) == expected_sessions
            assert len({item['profile'] for item in sessions}) == expected_sessions
            if expected_sessions == 1:
                assert report['input_identity']['status'] == 'identical'
                assert report['input_identity']['sha256'] == case['original_sha256']
            assert {item['pid'] for item in sessions} == set(report['excel_pids'].values())
            size = sum(p.stat().st_size for p in case_root.rglob('*') if p.is_file())
            row = {'index': state['completed'], 'case_id': case['id'], 'root': str(case_root),
                   'elapsed_seconds': time.monotonic() - cycle_started_monotonic, 'different_regions': differences, 'control_outcome': outcome,
                   'report_sha256': digest(retained / 'report.json'),
                   'native_receipt_sha256': digest(case_root / 'native-control.receipt.json'),
                   'retention_receipt_sha256': digest(retention / 'native-control.receipt.json'),
                   'logical_bytes': size, 'sessions': sessions}
            with (root / 'completed.jsonl').open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(row) + '\n')
            state['completed'] += 1
            state['visual_review_cycles'] = state.get('visual_review_cycles', 0) + int(outcome['visual_review_required'])
            state['retained_bytes'] += size
            assert state['retained_bytes'] < 6 * 2**30, 'Soak evidence budget reached'
            state['at'] = time.time()
            write_state(root, state)
            until = cycle_started_monotonic + args.interval
            while time.monotonic() < until:
                healthy()
                if (root / 'stop-after-current').exists():
                    break
                time.sleep(min(5, max(0, until - time.monotonic())))
        if state['status'] == 'running':
            state['status'] = 'pilot_completed' if args.cycles is not None else 'elapsed_observation_completed_pending_independent_audit'
        state.update(finished=time.time(), observation_seconds=time.monotonic() - state['observation_started_monotonic'])
        write_state(root, state)
    except BaseException as error:
        state.update(status='stopped_with_error', at=time.time(), error=repr(error))
        write_state(root, state)
        raise


if __name__ == '__main__':
    main()
