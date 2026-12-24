"""Probe hidden native exports with the unchanged admitted reference runtime."""
import importlib.util
import json
import os
from pathlib import Path
import time

import psutil

from native_resource_profile_recovery_v2 import publish_closed_profile_exits
from producer_revision_evidence import digest

BASE = Path(__file__).parent
POOL = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')
ROOT = Path('G:/deltasieve-work/post-icde2027/promoted-hidden-reference-fixture-native-20261212-1362')
PROOF = BASE / 'promoted-hidden-reference-native-fixture-20261212-1362.json'
HEALTH = Path('I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json')


def load(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def main():
    assert not ROOT.exists() and not PROOF.exists()
    stage_path = BASE / 'shared-local-runtime-candidate-20261212-1319.json'
    stage = json.loads(stage_path.read_bytes())
    runtime = Path(stage['runtime'])
    assert all(digest(runtime / name) == identity for name, identity in stage['files'].items())
    fixture_path = Path('I:/deltasieve-work/post-icde2027/promoted-hidden-reference-fixture-20261212-1361/fixture.json')
    fixture = json.loads(fixture_path.read_bytes())
    for role in ['original', 'candidate', 'plan']:
        assert digest(Path(fixture[role])) == fixture[role + '_sha256']
    qualification_path = BASE / 'native-control-guard-file-job-qualification-3475-20261206.json'
    qualification = json.loads(qualification_path.read_bytes())
    source = Path(qualification['source'])
    assert all(digest(source / name) == identity for name, identity in qualification['source_hashes'].items())
    guard = load('hidden_native_guard', source / 'native_control_guard.py')
    native = load('hidden_bounded', BASE / 'bounded-file-experiment-1315-20261203.py').native
    native.RESERVES = [(drive, 8 if drive in ['C', 'G'] else 4)
                       for drive in ['C', 'G', 'I', 'E', 'F', 'D', 'J', 'V', 'R']]

    def healthy():
        native.require_resources()
        health = json.loads(HEALTH.read_bytes())
        assert time.time() - health['timestamp'] < 20
        assert not health['wsl_pids'] and not health['action']
        assert health['sustained_pressure_seconds'] < 30 and not health['active']
        assert abs(psutil.Process(health['watcher_pid']).create_time() - health['watcher_birth']) < 0.01

    healthy()
    quarantines = {slot: (POOL / slot / 'in-use').read_bytes() for slot in ['slot-002', 'slot-003']}
    os.environ.update(
        EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',
        EXCEL_SHRINK_CAPTURE_DIR=str(runtime / 'office-capture'),
        EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='6',
        EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(POOL),
    )
    ROOT.mkdir()
    (ROOT / 'temp').mkdir()
    (ROOT / 'observatory').mkdir()
    guard.publish_json(ROOT / 'start-binding.json', dict(
        at=time.time(), stage_sha256=digest(stage_path),
        fixture_sha256=digest(fixture_path),
        scope='Synthetic hidden-view reference probe only; no production coverage credit.'))
    command = [
        'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe',
        '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
        str(runtime / 'office-capture/run-targeted-comparison.ps1'),
        '-Binary', str(runtime / 'deltasieve.exe'),
        '-Original', fixture['original'], '-Default', fixture['candidate'],
        '-Output', str(ROOT / 'comparison'),
        '-ObservatoryGroup', str(ROOT / 'observatory'),
        '-ReferencePlan', fixture['plan'],
        '-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600',
    ]
    receipt = guard.run_control(
        command, ROOT, native=native, profile_pool=POOL,
        publish_profile_exits=publish_closed_profile_exits,
        require_healthy_desktop=healthy, timeout_seconds=900)
    assert receipt['job_counters']['active_processes'] == 0
    reference_path = ROOT / 'comparison/reference.json'
    reference = json.loads(reference_path.read_bytes()) if reference_path.is_file() else None
    for role in ['original', 'candidate', 'plan']:
        assert digest(Path(fixture[role])) == fixture[role + '_sha256']
    assert all((POOL / slot / 'in-use').read_bytes() == value for slot, value in quarantines.items())
    assert all(digest(runtime / name) == identity for name, identity in stage['files'].items())
    result = dict(
        at=time.time(), status='native_reference_probe_closed_pending_interpretation',
        fixture_sha256=digest(fixture_path), stage_sha256=digest(stage_path),
        native_returncode=receipt['returncode'], reference=str(reference_path),
        reference_sha256=digest(reference_path) if reference else None,
        reference_status=reference.get('status') if reference else None,
        reference_error=reference.get('error') if reference else None,
        native_receipt_sha256=digest(ROOT / 'native-control.receipt.json'),
        coverage_credit=False,
        scope='Native probe only. Raw errors/nonrendering are retained; '
              'success requires independent image inspection and positive/negative controls. '
              'Default pipeline, hidden-state handling and all frozen assets unchanged.')
    guard.publish_json(PROOF, result)
    print(json.dumps({key: result[key] for key in [
        'status', 'native_returncode', 'reference_status']}))


if __name__ == '__main__':
    main()
