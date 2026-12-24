"""Supervise a closed boundary, two Original controls, and the unchanged resume."""

import argparse
import gzip
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time

import psutil

BASE = Path(__file__).parent
OUT = Path('I:/deltasieve-work/dwm-trace-analysis')
sys.path.insert(0, str(OUT))

import native_method_v117 as method
from health_state_publication import publish_health_json


INPUTS = BASE / 'dual-original-control-inputs-3923-20261207.json'
START = BASE / 'dual-original-control-start-3925-20261207.json'
STATUS = BASE / 'dual-original-control-progress-3925-20261207.json'
RESULT = BASE / 'dual-original-control-results-3925-20261207.json'
SAMPLES = Path('G:/deltasieve-work/post-icde2027/dual-original-lease-observations-3925-20261207.jsonl.gz')
POOL = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')
HEALTH = OUT / 'validation-health-20261205/current.json'


def load(name, filename):
    specification = importlib.util.spec_from_file_location(name, BASE / filename)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def publish(**fields):
    assert publish_health_json(STATUS, {'at': time.time(), **fields})


def current_health():
    health = json.loads(HEALTH.read_bytes())
    assert time.time() - health['timestamp'] < 20
    assert psutil.Process(health['watcher_pid']).create_time() == health['watcher_birth']
    assert not health['wsl_pids'] and not health['action']
    assert health['sustained_pressure_seconds'] < 30
    return health


def wait_for_quiet(starter):
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        current_health()
        try:
            return starter.require_quiet_health()
        except AssertionError:
            time.sleep(2)
    raise RuntimeError('Quiet-health gate not met; inspect before starting anything further')


def check_preparation():
    preparation = load('resume_preparation', 'prepare-controlled-resume-3921-20261207.py')
    preparation.prepare(True)
    method.verify_admission()
    inputs = json.loads(INPUTS.read_bytes())
    script = BASE / 'run-one-original-control-3923-20261207.py'
    assert method.digest(script) == inputs['controller_script_sha256']
    assert set(inputs['cases']) == {'startup-view', 'ordinary-original'}
    for case in inputs['cases'].values():
        assert not Path(case['root']).exists() and not Path(case['result']).exists()
        assert method.digest(Path(case['original'])) == case['original_sha256']
        assert method.digest(Path(case['candidate'])) == case['candidate_sha256'] == case['original_sha256']
    guard = json.loads((BASE / 'native-control-guard-file-job-qualification-3475-20261206.json').read_bytes())
    assert all(method.digest(Path(guard['source']) / name) == identity for name, identity in guard['source_hashes'].items())
    assert method.digest(OUT / 'Watch-ValidationHealth.py') == '46c464939e0a522b8e93026ae5810d3b493d2e980ae2b2b5837b64ce2a902cbd'
    current_health()
    return preparation, inputs


def observe_leases(controllers, starts):
    families = {}
    for name, process in controllers.items():
        if process.poll() is not None:
            continue
        try:
            owner = psutil.Process(process.pid)
            if owner.create_time() != starts[name]['birth']:
                continue
            families[name] = {child.pid: child.create_time() for child in owner.children(recursive=True)}
        except psutil.Error:
            continue
    leases = []
    for slot in ('slot-000', 'slot-001'):
        path = POOL / slot / 'in-use'
        try:
            marker = json.loads(path.read_bytes())
            process = psutil.Process(marker['owner_pid'])
            birth = process.create_time()
            assert abs(birth * 1000 - marker['owner_started_ms']) < 2
            case = [name for name, members in families.items() if members.get(process.pid) == birth]
            leases.append({'slot': slot, 'marker': marker, 'owner_birth': birth,
                           'verified_case': case[0] if len(case) == 1 else None})
        except FileNotFoundError:
            continue
        except (OSError, ValueError, KeyError, AssertionError, psutil.Error) as error:
            leases.append({'slot': slot, 'observation_error': type(error).__name__})
    return {'at': time.time(), 'leases': leases, 'live_control_names': sorted(families)}


def main(execute):
    preparation, inputs = check_preparation()
    if not execute:
        print(json.dumps({'status': 'all_static_control_and_resume_checks_passed_no_boundary_requested'}))
        return
    assert not any(path.exists() for path in (START, STATUS, RESULT, SAMPLES))
    state_path = BASE / (preparation.OLD + '-state.json')
    state = json.loads(state_path.read_bytes())
    assert state['status'] == 'running' and state['controller_birth'] == 1796597196.2205424
    controller = psutil.Process(state['controller_pid'])
    assert controller.create_time() == state['controller_birth']
    old_root = Path('I:/deltasieve-work/post-icde2027') / preparation.OLD
    stop = old_root / 'stop-after-current'
    assert not stop.exists(), 'Never overwrite a pressure stop or another requested boundary'
    stop.write_text(preparation.STOP_TEXT, encoding='utf-8')
    publish(status='waiting_for_current_workbook_boundary', controller_pid=controller.pid,
            controller_birth=controller.create_time())
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        current_health()
        try:
            still_same = controller.is_running() and controller.create_time() == state['controller_birth']
        except psutil.Error:
            still_same = False
        if not still_same:
            break
        time.sleep(1)
    else:
        raise RuntimeError('The same corpus controller is still live; observe it instead of restarting')
    preparation.prepare(False)
    starter = load('controlled_start', 'start-controlled-resume-3926-20261207.py')
    health = wait_for_quiet(starter)
    closure = json.loads(preparation.CLOSURE.read_bytes())
    admission = {
        'at': time.time(), 'status': 'two_original_controls_admitted_after_closed_boundary',
        'inputs_sha256': method.digest(INPUTS), 'boundary_sha256': method.digest(preparation.CLOSURE),
        'runtime_admission_sha256': method.digest(method.ADMISSION), 'health': health,
        'profile_capacity': 4, 'initial_usable_slots_released': ['slot-000', 'slot-001'],
        'quarantine': closure['quarantine'],
        'scope': 'At most two Original-only workflows, one lane each. Not two paired workers. No profile-cap expansion, quarantine removal, input mutation or scientific admission.',
    }
    START.write_text(json.dumps(admission, indent=2), encoding='utf-8')
    controllers = {}
    starts = {}
    for name in inputs['cases']:
        stdout = (OUT / f'dual-original-{name}-3925-20261207.stdout.log').open('xb')
        stderr = (OUT / f'dual-original-{name}-3925-20261207.stderr.log').open('xb')
        process = subprocess.Popen([sys.executable, str(BASE / 'run-one-original-control-3923-20261207.py'), '--case', name],
                                   cwd=str(BASE), stdout=stdout, stderr=stderr,
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        controllers[name] = process
        starts[name] = {'pid': process.pid, 'birth': psutil.Process(process.pid).create_time()}
        with (BASE / f'dual-original-{name}-start-3925-20261207.json').open('x', encoding='utf-8') as stream:
            json.dump(starts[name], stream)
    publish(status='original_controls_running', controllers=starts)
    overlap = []
    pressure_observed = False
    with gzip.open(SAMPLES, 'xt', encoding='utf-8') as stream:
        while any(process.poll() is None for process in controllers.values()):
            sample = observe_leases(controllers, starts)
            stream.write(json.dumps(sample) + '\n')
            stream.flush()
            valid = [item for item in sample['leases'] if item.get('verified_case')]
            if len(valid) == 2 and len({item['verified_case'] for item in valid}) == 2:
                assert len({item['marker']['owner_pid'] for item in valid}) == 2
                assert len({item['marker']['lease_id'] for item in valid}) == 2
                if not overlap:
                    overlap.append(sample)
            assert len(list(POOL.glob('slot-*'))) == 4
            for slot, identity in closure['quarantine'].items():
                assert method.digest(POOL / slot / 'in-use') == identity
            health = json.loads(HEALTH.read_bytes())
            if health.get('action') or health.get('wsl_pids'):
                pressure_observed = True
            time.sleep(.5)
    outcomes = {}
    for name, process in controllers.items():
        assert process.returncode == 0, 'Inspect that exact control and its owned-job receipts before resuming'
        result_path = Path(inputs['cases'][name]['result'])
        value = json.loads(result_path.read_bytes())
        receipt_path = Path(value['native_receipt'])
        assert method.digest(receipt_path) == value['native_receipt_sha256']
        receipt = json.loads(receipt_path.read_bytes())
        assert receipt['job_counters']['active_processes'] == 0
        outcomes[name] = {'path': str(result_path), 'sha256': method.digest(result_path),
                          'native_returncode': value['native_returncode'], 'native_receipt_sha256': method.digest(receipt_path)}
    assert not any((POOL / slot / 'in-use').exists() for slot in ('slot-000', 'slot-001'))
    result = {
        'at': time.time(), 'status': 'controls_closed_pending_assessment_and_resume',
        'controllers': starts, 'outcomes': outcomes, 'verified_distinct_concurrent_lease_sample': overlap,
        'lease_observations_sha256': method.digest(SAMPLES), 'pressure_stop_observed': pressure_observed,
        'scope': 'Actual process-birth-bound descendants and distinct live profile owners/tokens observed when available. Diagnostic outcomes remain separate from paired-workbook coverage. No multi-day or two-paired-worker claim.',
    }
    RESULT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    publish(status='controls_closed_pending_quiet_resume', controllers=starts, overlap_verified=bool(overlap))
    assert not pressure_observed, 'Inspect desktop-pressure interruption before resuming'
    wait_for_quiet(starter)
    starter.main(True)
    publish(status='ordinary_queue_resumed_after_closed_controls', controllers=starts, overlap_verified=bool(overlap))
    print(json.dumps({'status': 'ordinary_queue_resumed_after_closed_controls', 'outcomes': outcomes,
                      'distinct_concurrent_leases_observed': bool(overlap)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    main(parser.parse_args().execute)
