"""Run one admitted Original-only control in its own guarded native job."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import zipfile

import psutil

import native_method_v117 as method
from native_resource_profile_recovery_v2 import publish_closed_profile_exits
from producer_revision_evidence import digest


BASE = Path(__file__).parent
INPUTS = BASE / 'dual-original-control-inputs-3923-20261207.json'
ADMISSION = BASE / 'dual-original-control-start-3925-20261207.json'
CLOSURE = BASE / 'controlled-native-boundary-3922-20261207.json'
HEALTH = Path('I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json')
POOL = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')
RESERVES = [('D', 32), ('G', 100), ('V', 32), ('I', 16), ('J', 16), ('C', 20), ('E', 16), ('F', 16)]


def load(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def verify_boundary(start):
    assert digest(CLOSURE) == start['boundary_sha256']
    boundary = json.loads(CLOSURE.read_bytes())
    assert boundary['status'] == 'supervised_boundary_closed_exact_suffix_prepared'
    state = boundary['state']
    state_path = BASE / (boundary['source_package'] + '-state.json')
    assert digest(state_path) == boundary['state_sha256']
    assert state['status'] == 'stopped_at_boundary'
    try:
        assert psutil.Process(state['controller_pid']).create_time() != state['controller_birth']
    except psutil.NoSuchProcess:
        pass
    for item in boundary['closed_receipts']:
        path = Path(item['path'])
        assert digest(path) == item['sha256']
        receipt = json.loads(path.read_bytes())
        for phase in ('native', 'retention'):
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
    assert len(list(POOL.glob('slot-*'))) == 4
    for slot, identity in boundary['quarantine'].items():
        assert digest(POOL / slot / 'in-use') == identity
    return boundary


def main(case_name):
    admission = method.verify_admission()
    runtime = Path(admission['runtime'])
    start = json.loads(ADMISSION.read_bytes())
    assert digest(INPUTS) == start['inputs_sha256']
    inputs = json.loads(INPUTS.read_bytes())
    assert digest(Path(__file__)) == inputs['controller_script_sha256']
    assert set(inputs['cases']) == {'startup-view', 'ordinary-original'}
    case = inputs['cases'][case_name]
    boundary = verify_boundary(start)
    for role in ('original', 'candidate'):
        assert digest(Path(case[role])) == case[role + '_sha256']
    assert case['original_sha256'] == case['candidate_sha256']
    root = Path(case['root'])
    assert root.parent.resolve() == Path('E:/deltasieve-work/post-icde2027').resolve()
    assert not root.exists()

    guard_proof = json.loads((BASE / 'native-control-guard-file-job-qualification-3475-20261206.json').read_bytes())
    guard_source = Path(guard_proof['source'])
    assert all(digest(guard_source / name) == identity for name, identity in guard_proof['source_hashes'].items())
    guard = load('native_control_guard', guard_source / 'native_control_guard.py')
    native = load('bounded_file', BASE / 'bounded-file-experiment-1315-20261203.py').native
    native.RESERVES = RESERVES
    pressure_since = None

    def healthy():
        nonlocal pressure_since
        native.require_resources()
        health = json.loads(HEALTH.read_bytes())
        assert time.time() - health['timestamp'] < 20
        assert not health['active'], 'A corpus controller must remain stopped during these controls'
        assert not health['wsl_pids'] and not health['action']
        assert health['sustained_pressure_seconds'] < 30
        assert psutil.Process(health['watcher_pid']).create_time() == health['watcher_birth']
        pressure = health['dwm_one_core_percent'] > 80 or health['system_cpu_percent'] > 85 or health['available_ram_gib'] < 10
        if pressure:
            if pressure_since is None:
                pressure_since = time.monotonic()
            assert time.monotonic() - pressure_since < 30, 'Sustained desktop pressure during owned control'
        else:
            pressure_since = None

    healthy()
    root.mkdir()
    (root / 'temp').mkdir()
    (root / 'observatory').mkdir()
    quarantine = {slot: (POOL / slot / 'in-use').read_bytes() for slot in ('slot-002', 'slot-003')}
    os.environ.update(
        EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',
        EXCEL_SHRINK_CAPTURE_DIR=str(runtime / 'office-capture'),
        EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='4',
        EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(POOL),
    )
    command = [
        'powershell.exe', '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
        str(runtime / 'office-capture/run-targeted-comparison.ps1'),
        '-Binary', str(runtime / 'deltasieve.exe'), '-Original', case['original'],
        '-Default', case['candidate'], '-Output', str(root / 'comparison'),
        '-ObservatoryGroup', str(root / 'observatory'), '-ChartCaptureMode', 'conservative',
        '-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600',
    ]
    guard.publish_json(root / 'start-binding.json', {
        'at': time.time(), 'case': case_name, 'admission_sha256': digest(ADMISSION),
        'inputs_sha256': digest(INPUTS), 'boundary_sha256': digest(CLOSURE),
        'runtime_admission_sha256': digest(method.ADMISSION),
        'scope': 'Original-only diagnostic. Peer control may own the other usable slot; all leases remain exclusive.',
    })
    receipt = guard.run_control(
        command, root, native=native, profile_pool=POOL,
        publish_profile_exits=publish_closed_profile_exits,
        require_healthy_desktop=healthy, timeout_seconds=900,
    )
    assert receipt['job_counters']['active_processes'] == 0
    assert not list((root / 'comparison').glob('resident-SD-*'))
    for slot, value in quarantine.items():
        assert (POOL / slot / 'in-use').read_bytes() == value
    for role in ('original', 'candidate'):
        assert digest(Path(case[role])) == case[role + '_sha256']
    result = {
        'at': time.time(), 'case': case_name, 'native_receipt': str(root / 'native-control.receipt.json'),
        'native_receipt_sha256': digest(root / 'native-control.receipt.json'),
        'native_returncode': receipt['returncode'], 'owned_job_active_processes': 0,
        'candidate_lane_opened': False, 'researcher_reviewed': False,
        'input_binding_sha256': digest(INPUTS),
        'scope': 'Two byte-identical inputs dispatch only the Original lane. No SheetShrink result, paired pixel comparison, exclusion or validation credit is inferred.',
    }
    saved = root / 'comparison/original.xlsx'
    if saved.is_file():
        with zipfile.ZipFile(saved) as archive:
            book = ET.fromstring(archive.read('xl/workbook.xml'))
        view = book.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}bookViews/{http://schemas.openxmlformats.org/spreadsheetml/2006/main}workbookView')
        result['saved_native_active_tab'] = int(view.get('activeTab', '0')) if view is not None else None
    if receipt['returncode']:
        failure = root / 'comparison/failure.json'
        assert failure.is_file()
        result.update(status='original_native_failed_pending_interpretation', failure=json.loads(failure.read_bytes()),
                      failure_sha256=digest(failure))
    else:
        retention = root / 'retention'
        retention.mkdir()
        (retention / 'temp').mkdir()
        retained = root / 'retained'
        packaged = guard.run_control(
            [str(runtime / 'deltasieve.exe'), 'retain-comparison', str(root / 'comparison'), str(retained)],
            retention, native=native, profile_pool=POOL,
            publish_profile_exits=publish_closed_profile_exits, require_healthy_desktop=healthy,
        )
        assert packaged['returncode'] == 0 and packaged['job_counters']['active_processes'] == 0
        archive = load('archive', BASE / 'qualify-archive-evidence-20261201.py')
        report, missing = archive.verify_bundle(retained / 'report.json')
        assert not missing and report['input_identity']['status'] == 'identical'
        assert report['state_decisions']['SD']['status'] == report['state_decisions']['SDR']['status'] == 'skipped_identical_input'
        result.update(status='original_native_completed_pending_interpretation',
                      report=str(retained / 'report.json'), report_sha256=digest(retained / 'report.json'),
                      state_decisions=report['state_decisions'], retention_receipt_sha256=digest(retention / 'native-control.receipt.json'))
    guard.publish_json(Path(case['result']), result)
    print(json.dumps({key: value for key, value in result.items() if key != 'failure'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=['startup-view', 'ordinary-original'], required=True)
    main(parser.parse_args().case)
