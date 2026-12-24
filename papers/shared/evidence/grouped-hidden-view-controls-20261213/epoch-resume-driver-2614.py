"""Observe one exact private hidden-sheet context without claiming corpus coverage."""

from contextlib import contextmanager
import importlib.util
import msvcrt
import json
import os
from pathlib import Path
import time

import psutil
from bounded_health_read_v1 import read_health

from native_resource_profile_recovery_v2 import publish_closed_profile_exits
from producer_revision_evidence import digest


BASE = Path(__file__).parent
POOL = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')
PROOF = BASE / 'grouped-followup-F-native-20261213-2614.json'
STATE = BASE / 'grouped-followup-F-native-20261213-2614-state.json'
HEALTH = Path('I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json')


def write_state(value):
    pending = STATE.with_suffix('.next')
    pending.write_text(json.dumps(value, indent=2), encoding='utf-8')
    pending.replace(STATE)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def capture_command(runtime, case, root):
    return [
        'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe',
        '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
        str(runtime / 'office-capture/run-targeted-comparison.ps1'),
        '-Binary', str(runtime / 'deltasieve.exe'),
        '-Original', case['original'], '-Default', case['candidate'],
        '-WorksheetView', case['request'],
        '-Output', str(root / 'comparison'),
        '-ObservatoryGroup', str(root / 'observatory'),
        '-ChartCaptureMode', 'deterministic',
        '-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600',
    ]


def require_closed_receipt(receipt, expected_command):
    if receipt.get('command') != expected_command:
        raise ValueError('Closed job command differs from the planned observation')
    if type(receipt.get('returncode')) is not int or receipt['returncode'] != 0:
        raise ValueError('Failed job cannot be reused as a completed comparison')
    active = receipt.get('job_counters', {}).get('active_processes')
    if type(active) is not int or active != 0:
        raise ValueError('Job exit is not proven; do not reuse or restart it')


def validate_closed_case(case, root, stage_path, plan_path, archive):
    """Reuse only fully closed, exact-source native and retention observations."""
    stage = json.loads(stage_path.read_bytes())
    runtime = Path(stage['runtime'])
    binding = json.loads((root / 'start-binding.json').read_bytes())
    if (binding.get('stage_sha256') != digest(stage_path)
            or binding.get('view_plan_sha256') != digest(plan_path)
            or binding.get('case') != case):
        raise ValueError('Existing case belongs to another runtime, plan or input pair')
    for role in ('original', 'candidate'):
        if digest(Path(case[role])) != case[role + '_sha256']:
            raise ValueError('Current source input no longer matches the planned case')
    native_path = root / 'native-control.receipt.json'
    retention_path = root / 'retention/native-control.receipt.json'
    native = json.loads(native_path.read_bytes())
    retained = json.loads(retention_path.read_bytes())
    require_closed_receipt(native, capture_command(runtime, case, root))
    require_closed_receipt(retained, [
        str(runtime / 'deltasieve.exe'), 'retain-comparison',
        str(root / 'comparison'), str(root / 'retained'),
    ])
    report_path = root / 'retained/report.json'
    identity = digest(report_path)
    report, missing = archive.verify_bundle(report_path)
    if missing or digest(report_path) != identity:
        raise ValueError('Retained source bundle is missing, inconsistent or changing')
    if report['capture_policy'] != 'targeted-content-grid-v79':
        raise ValueError('Existing comparison used another capture policy')
    if not any(pair['left'] == 'OR' and pair['right'] == 'SDR' for pair in report['comparisons']):
        raise ValueError('Existing comparison lacks the rebuilt Original/candidate pair')
    view = report['observation_view']
    if (view['version'] != 2 or view['worksheets'] != case['worksheets']
            or view['capture_scope'] != 'requested_worksheets'
            or view['original']['source_sha256'] != case['original_sha256']
            or view['default']['source_sha256'] != case['candidate_sha256']
            or report['workbook_inventory']['original_sha256'] != case['original_sha256']):
        raise ValueError('Existing report does not match the exact observation context')
    if digest(Path(case['request'])) != case['request_sha256']:
        raise ValueError('Current observation request changed')
    return {
        'id': case['id'],
        'different_regions': report['portable_report']['different_regions'],
        'report': str(report_path),
        'report_sha256': identity,
        'native_receipt_sha256': digest(native_path),
        'retention_receipt_sha256': digest(retention_path),
    }


@contextmanager
def epoch_lock(path):
    """The OS releases this exclusive controller lock even after a crash."""
    with path.open('a+b') as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError('Another controller owns this epoch; do not resume it') from error
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def main():

    previous_path = BASE / 'grouped-followup-J-native-20261213-2577.json'
    previous = json.loads(previous_path.read_bytes())
    assert len(previous['results']) == 128
    for result in previous['results']:
        report_path = Path(result['report'])
        assert digest(report_path) == result['report_sha256']
        previous_root = report_path.parent.parent
        for directory in (previous_root, previous_root / 'retention'):
            closed = json.loads((directory / 'native-control.receipt.json').read_bytes())
            assert closed['returncode'] == 0 and closed['job_counters']['active_processes'] == 0
    stage_path = BASE / 'grouped-release-runtime-candidate-20261213-2470.json'
    stage = json.loads(stage_path.read_bytes())
    runtime = Path(stage['runtime'])
    assert stage['status'] == 'private_candidate_pending_native_qualification'
    assert all(digest(runtime / name) == identity for name, identity in stage['files'].items())
    audit_path = BASE / 'grouped-followup-F-plan-20261213-2613.json'
    preparation = json.loads(audit_path.read_bytes())
    assert preparation['status'] == 'grouped_native_pilot_plan'
    cases = preparation['pilot']
    build = json.loads(Path(stage['build_proof']).read_bytes())
    assert digest(Path(stage['build_proof'])) == stage['build_proof_sha256']
    assert all(digest(Path(build['source']) / name) == identity for name, identity in build['source_hashes'].items())
    qualification = json.loads((BASE / 'native-control-guard-file-job-qualification-3475-20261206.json').read_bytes())
    source = Path(qualification['source'])
    assert all(digest(source / name) == identity for name, identity in qualification['source_hashes'].items())
    guard = load('large_native_guard', source / 'native_control_guard.py')
    native = load('large_bounded', BASE / 'bounded-file-experiment-1315-20261203.py').native
    native.RESERVES = [(drive, 8 if drive in ['C', 'G'] else 4) for drive in ['C', 'G', 'I', 'E', 'F', 'D', 'J', 'V', 'R']]

    def healthy():
        native.require_resources()
        health = read_health(HEALTH)
        assert time.time() - health['timestamp'] < 20
        assert not health['wsl_pids'] and not health['action']
        assert health['sustained_pressure_seconds'] < 30 and not health['active']
        assert abs(psutil.Process(health['watcher_pid']).create_time() - health['watcher_birth']) < 0.01

    healthy()
    admission_path = BASE / 'runtime-grouped-view-v176-admission-20261213-2478.json'
    admission = json.loads(admission_path.read_bytes())
    assert admission['status'] == 'qualified_for_exact_grouped_release_controls'
    assert admission['stage_manifest_sha256'] == digest(stage_path)
    assert len(admission['records']) == 6
    quarantine = {slot: (POOL / slot / 'in-use').read_bytes() for slot in ['slot-002', 'slot-003']}
    os.environ.update(
        EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',
        EXCEL_SHRINK_CAPTURE_DIR=str(runtime / 'office-capture'),
        EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='6',
        EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(POOL),
    )
    archive = load('large_archive', BASE / 'qualify-archive-evidence-20261201.py')
    results = []
    reused = 0
    write_state({'status': 'running', 'at': time.time(), 'completed': results})
    for case in cases:
        healthy()
        for role in ['original', 'candidate']:
            assert digest(Path(case[role])) == case[role + '_sha256']
        root = Path('F:/deltasieve-work/post-icde2027') / ('gc2614-' + case['id'][:20])
        if root.exists():
            result = validate_closed_case(case, root, stage_path, audit_path, archive)
            assert all((POOL / slot / 'in-use').read_bytes() == value
                       for slot, value in quarantine.items())
            results.append(result)
            reused += 1
            write_state({'status': 'running', 'at': time.time(), 'completed': results,
                         'reused_closed_comparisons': reused})
            continue
        if results:
            time.sleep(30)
        healthy()
        root.mkdir()
        (root / 'temp').mkdir()
        (root / 'observatory').mkdir()
        guard.publish_json(root / 'start-binding.json', {
            'at': time.time(), 'stage_sha256': digest(stage_path),
            'view_plan_sha256': digest(audit_path), 'case': case,
            'scope': 'Qualification only; no production admission or coverage credit.',
        })
        command = capture_command(runtime, case, root)
        write_state({'status': 'running', 'at': time.time(), 'completed': results, 'current': case['id'], 'root': str(root)})
        receipt = guard.run_control(
            command, root, native=native, profile_pool=POOL,
            publish_profile_exits=publish_closed_profile_exits,
            require_healthy_desktop=healthy, timeout_seconds=1800,
        )
        assert receipt['job_counters']['active_processes'] == 0
        if receipt['returncode'] != 0:
            raise RuntimeError('Native comparison failed; inspect owned failure and receipt before retry')
        retention = root / 'retention'
        retention.mkdir()
        (retention / 'temp').mkdir()
        retained = root / 'retained'
        closed = guard.run_control(
            [str(runtime / 'deltasieve.exe'), 'retain-comparison', str(root / 'comparison'), str(retained)],
            retention, native=native, profile_pool=POOL,
            publish_profile_exits=publish_closed_profile_exits,
            require_healthy_desktop=healthy,
        )
        assert closed['returncode'] == 0 and closed['job_counters']['active_processes'] == 0
        result = validate_closed_case(case, root, stage_path, audit_path, archive)
        assert all((POOL / slot / 'in-use').read_bytes() == value
                   for slot, value in quarantine.items())
        results.append(result)
        write_state({'status': 'running', 'at': time.time(), 'completed': results})
    assert all(digest(Path(case[role])) == case[role + '_sha256'] for case in cases for role in ['original', 'candidate'])
    assert all(digest(runtime / name) == identity for name, identity in stage['files'].items())
    result = {'at': time.time(), 'status': 'source_bound_hidden_view_pilot_closed_pending_source_audit',
              'stage_sha256': digest(stage_path), 'view_plan_sha256': digest(audit_path),
              'results': results, 'reused_closed_comparisons': reused, 'coverage_credit': False,
              'scope': 'Explicit grouped-target private-view diagnostic only. Visibility is an observation context, not a proven semantically irrelevant normalization. Source gates, complete hidden-view scope and production admission remain pending.'}
    guard.publish_json(PROOF, result)
    write_state(dict(result, status='attempts_completed'))
    print(json.dumps({'status': result['status'], 'results': results}))


if __name__ == '__main__':
    with epoch_lock(STATE.with_suffix('.controller.lock')):
        # A duplicate launch must not overwrite an active or completed state.
        if PROOF.exists():
            raise FileExistsError('Epoch is already sealed; no comparisons restarted')
        try:
            main()
        except Exception as error:
            if STATE.is_file():
                state = json.loads(STATE.read_bytes())
                state.update(status='stopped_with_error', at=time.time(), error=repr(error))
                write_state(state)
            raise
