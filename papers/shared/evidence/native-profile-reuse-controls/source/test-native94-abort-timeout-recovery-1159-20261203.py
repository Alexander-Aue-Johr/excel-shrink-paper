"""Exercise real startup abort and opened-Excel timeout in a bounded private pool."""
import gzip
import importlib.util
import json
import os
import time
from pathlib import Path

import psutil

BASE = Path(__file__).parent
ROOT = Path('D:/DSV2/native94-abort-timeout-recovery-1159-20261203')
PROOF = BASE / 'native94-abort-timeout-recovery-proof-1159-20261203.json'
spec = importlib.util.spec_from_file_location('faults', BASE / 'test-native94-excel-crash-recovery-1082-20261203.py')
faults = importlib.util.module_from_spec(spec)
spec.loader.exec_module(faults)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def publish(proof):
    PROOF.write_text(json.dumps(proof, indent=2))


def owned_native(job, binary):
    markers = [read(path) for path in (ROOT / 'profiles').glob('slot-*/in-use')]
    if not markers or len({marker['owner_pid'] for marker in markers}) != 1:
        return None
    process = psutil.Process(markers[0]['owner_pid'])
    assert process.exe().lower() == str(binary).lower()
    assert process.pid in set(job.process_ids())
    assert all(abs(process.create_time() * 1000 - marker['owner_started_ms']) < 20 for marker in markers)
    return process, markers


def inject_fault(label, job, output, binary):
    try:
        binding = owned_native(job, binary)
        if binding is None:
            return None
        owner, markers = binding
        telemetry_path = output / 'telemetry.json'
        telemetry = read(telemetry_path) if telemetry_path.exists() else {}
        lane = next((lane for lane in telemetry.get('lanes', []) if lane['id'] == 'O'), {})
        identity = dict(owner_pid=owner.pid, owner_birth=owner.create_time(), leases=markers,
                        telemetry_revision=telemetry.get('revision'), original_steps=lane.get('steps', {}))
        if label == 'startup-abort':
            if lane.get('steps', {}).get('open') == 'done':
                return None
            assert psutil.Process(owner.pid).create_time() == identity['owner_birth']
            identity.update(action='terminate_exact_owned_job_before_original_open_completed',
                            owned_pids=list(job.process_ids()))
            job.terminate()
            return identity
        if label != 'opened-excel-timeout' or lane.get('steps', {}).get('open') != 'done':
            return None
        excel = psutil.Process(lane['pid'])
        birth = excel.create_time()
        assert excel.name().lower() == 'excel.exe'
        assert excel.pid in set(job.process_ids())
        assert excel.pid in {child.pid for child in owner.children(recursive=True)}
        assert abs(birth * 1000 - lane['process_started_at']) < 20
        assert psutil.Process(excel.pid).create_time() == birth
        excel.suspend()
        identity.update(action='suspend_exact_opened_owned_excel_until_operation_timeout',
                        excel_pid=excel.pid, excel_birth=birth)
        return identity
    except (FileNotFoundError, PermissionError, json.JSONDecodeError, KeyError, psutil.NoSuchProcess):
        return None



def certify_aborted_owned_job(output, fault, counters):
    """Publish the existing recovery contract only after this exact Job is empty."""
    assert counters['active_processes'] == 0
    owner_pid = fault['owner_pid']
    try:
        owner = psutil.Process(owner_pid)
        assert abs(owner.create_time() - fault['owner_birth']) > .001
    except psutil.NoSuchProcess:
        pass
    leases = []
    started_ms = None
    for marker_path in (ROOT / 'profiles').glob('slot-*/in-use'):
        marker = read(marker_path)
        assert marker['owner_pid'] == owner_pid
        assert abs(marker['owner_started_ms'] - fault['owner_birth'] * 1000) < 20
        assert Path(marker['session']).parent.parent == output
        if started_ms is not None:
            assert started_ms == marker['owner_started_ms']
        started_ms = marker['owner_started_ms']
        leases.append(dict(lease_id=marker['lease_id'], profile_directory=str(marker_path.parent),
                           session=marker['session']))
    assert leases and len(leases) <= 2
    receipt = output / f'owned-job-exit-{owner_pid}-{started_ms}.json'
    data = dict(whole_job_exit_confirmed=True, owner_pid=owner_pid,
                owner_started_ms=started_ms, profile_leases=leases,
                closed_job_counters=counters,
                scope='Supervising fault harness observed exact owned MemoryJob active_processes zero after termination. No inference from owner PID absence alone.')
    with receipt.open('x') as stream:
        json.dump(data, stream, indent=2)
    return dict(path=str(receipt), sha256=faults.bounded.native.digest(receipt), profile_leases=len(leases))


def run_case(label, row, runtime, environment, proof):
    output = ROOT / label
    command = [
        'powershell.exe', '-STA', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
        str(runtime / 'office-capture/run-targeted-comparison.ps1'), '-Binary', str(runtime / 'deltasieve.exe'),
        '-Original', row['original'], '-Default', row['sheetshrink'], '-Output', str(output),
        '-ObservatoryGroup', str(ROOT / 'observatory'), '-OperationTimeoutSeconds',
        '15' if label == 'opened-excel-timeout' else '90', '-CaptureIdleTimeoutSeconds', '120',
    ]
    started = time.time()
    fault = None
    suspended = None
    faults.require_resources()
    with (ROOT / f'{label}.log').open('xb') as log:
        with faults.bounded.native.MemoryJob(faults.bounded.native.HELPERS, 12 * 1024**3) as job:
            process = job.spawn(command, cwd='D:/DSV2', env=environment, stdout=log, stderr=log)
            psutil.Process(process.pid).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
            try:
                while process.poll() is None:
                    faults.require_resources()
                    if job.memory_events() or time.time() - started > 420:
                        raise RuntimeError('Fault case exceeded its resource or time budget')
                    assert len(list((ROOT / 'profiles').glob('slot-*'))) <= 2
                    if label in ('startup-abort', 'opened-excel-timeout') and fault is None:
                        fault = inject_fault(label, job, output, runtime / 'deltasieve.exe')
                        if fault:
                            if fault.get('excel_pid'):
                                suspended = fault['excel_pid'], fault['excel_birth']
                            proof['injections'][label] = fault
                            publish(proof)
                    time.sleep(.05)
                counters = faults.bounded.native.wait_for_owned_job_exit(job, timeout_seconds=30)
            finally:
                # If an unexpected harness failure leaves our suspended child alive,
                # restore it before the owned Job closes. Never touch another birth.
                if suspended:
                    try:
                        child = psutil.Process(suspended[0])
                        if child.create_time() == suspended[1]:
                            child.resume()
                    except psutil.NoSuchProcess:
                        pass
    result = dict(label=label, command=command, returncode=process.returncode,
                  elapsed_seconds=time.time()-started, job_counters=counters)
    if label == 'startup-abort':
        assert fault is not None
        result['owned_job_exit_certificate'] = certify_aborted_owned_job(output, fault, counters)
    proof['last_closed_execution'] = result
    publish(proof)
    assert counters['active_processes'] == 0
    if label in ('startup-abort', 'opened-excel-timeout', 'malformed-workbook'):
        if label != 'malformed-workbook':
            assert fault is not None, 'Required fault was not injected'
        assert process.returncode != 0, 'Injected failure must not report comparison success'
        failure_path = output / 'failure.json'
        if failure_path.exists():
            result['failure'] = read(failure_path)
        if label == 'opened-excel-timeout':
            assert failure_path.exists()
            error = str(result['failure'].get('error', '')).lower()
            assert any(word in error for word in ('timed out', 'timeout', 'deadline', 'did not reply within')), result['failure']
        if label == 'malformed-workbook':
            assert failure_path.exists()
            error = str(result['failure'].get('error', '')).lower()
            if 'zip' not in error and 'archive' not in error:
                # Malformed ZIP input fails before the CLI failure boundary.
                # The launcher deliberately stops the queue rather than inventing
                # an input verdict. Bind that receipt to the actual ZIP error log.
                assert result['failure']['kind'] == 'comparison_process_exit'
                assert result['failure']['stop_queue'] is True
                log_path = ROOT / f'{label}.log'
                assert 'Error: invalid Zip archive: Could not find central directory end' in log_path.read_text(errors='replace')
                result['early_input_failure'] = dict(
                    cause='controlled_invalid_zip', launcher_queue_stopped=True,
                    log_sha256=faults.bounded.native.digest(log_path),
                    scope='Supervised controlled-fixture diagnosis only; production may not automatically skip unknown failures.',
                )
    else:
        assert process.returncode == 0, result
        report_path = output / 'report.json'
        report = read(report_path)
        assert report['workbook_inventory']['original_sha256'] == row['original_sha256']
        expected_sheets = {sheet['name'] for sheet in row['worksheets']}
        assert {sheet['name'] for sheet in report['workbook_inventory']['sheets']} == expected_sheets
        findings = [item for comparison in report['comparisons'] for item in comparison['findings']]
        assert {item['sheet'] for item in findings}.issubset(expected_sheets)
        # B deliberately has an empty capture plan. It must not inherit A's
        # six captures; A's successful recoveries still require actual pixels.
        assert findings or label == 'different-workbook'
        if not findings:
            assert all(value == 0 for value in report['capture_counts'].values())
        assert all(item['pixels_compared'] and not any(item.get(key, False) for key in (
            'pixels_differ', 'geometry_differs', 'rendering_differs', 'blank_margin_ignored',
            'capture_extent_ignored', 'empty_geometry_ignored',
        )) for item in findings)
        assert not list((ROOT / 'profiles').glob('slot-*/in-use'))
        telemetry = read(output / 'telemetry.json')
        if not findings:
            assert all(not lane.get('recent_captures') and lane.get('captures_total', 0) == 0 for lane in telemetry['lanes'])
        result.update(report_sha256=faults.bounded.native.digest(report_path), capture_counts=report['capture_counts'],
                      telemetry_run_id=telemetry['run_id'], original_sha256=row['original_sha256'],
                      observed_sheet_names=sorted(expected_sheets))
    result['profile_slots'] = sorted(path.name for path in (ROOT / 'profiles').glob('slot-*'))
    return result


def main():
    owners = [p.pid for p in psutil.process_iter(['name', 'cmdline'])
              if (p.info['name'] or '').lower() in ('deltasieve.exe', 'excel-shrink.exe')
              and any(arg in ('targeted-compare', 'reference-compare') for arg in p.info['cmdline'] or [])]
    assert len(owners) <= 1, owners
    manifest_path = BASE / 'runtime-png-partition-v94-1005-20261203.json'
    manifest = read(manifest_path)
    runtime = Path(manifest['runtime'])
    for name, identity in manifest['files'].items():
        assert faults.bounded.native.digest(runtime / name) == identity
    names = ['Congress Run Taxa Data Final_81a3feb23ce5.xlsx', 'Chemical_Canister_final_cc1ae818bee1.xlsx']
    with gzip.open(BASE / 'all-corpus-validation-inventory-hidden-row-v90-staged-1020-20261203.jsonl.gz', 'rt') as stream:
        rows = {row['name']: row for row in map(json.loads, stream) if row['name'] in names}
    assert set(rows) == set(names)
    row, different = (rows[name] for name in names)
    assert not ({sheet['name'] for sheet in row['worksheets']} & {sheet['name'] for sheet in different['worksheets']})
    for selected in rows.values():
        for key in ('original', 'sheetshrink'):
            assert faults.bounded.native.digest(Path(selected[key])) == selected[key + '_sha256']
    ROOT.mkdir()
    (ROOT / 'temp').mkdir()
    (ROOT / 'observatory').mkdir()
    environment = dict(os.environ, EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(ROOT / 'profiles'),
                       EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='2', EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',
                       EXCEL_SHRINK_CAPTURE_DIR=str(runtime / 'office-capture'),
                       TEMP=str(ROOT / 'temp'), TMP=str(ROOT / 'temp'))
    proof = dict(started=time.time(), status='running', manifest_sha256=faults.bounded.native.digest(manifest_path),
                 binary_sha256=manifest['binary_sha256'], original_sha256=row['original_sha256'],
                 candidate_sha256=row['sheetshrink_sha256'], injections={}, attempts=[], additional_attempts=[],
                 harness_sha256=faults.bounded.native.digest(Path(__file__)),
                 other_native_owners_at_start=owners,
                 scope='Actual startup abort, opened-Excel operation timeout and same private two-profile-pool recovery. Not a complete fault matrix, state-leakage qualification or48hclaim.')
    publish(proof)
    for label in ('startup-abort', 'recovery-after-startup-abort', 'opened-excel-timeout', 'recovery-after-timeout'):
        proof['attempts'].append(run_case(label, row, runtime, environment, proof))
        publish(proof)
    malformed = ROOT / 'deliberately-invalid-archive.xlsx'
    malformed.write_bytes(b'Controlled malformed workbook: this is not a ZIP archive.\n')
    invalid_row = dict(row, original=str(malformed), original_sha256=faults.bounded.native.digest(malformed))
    for label, selected in [
        ('malformed-workbook', invalid_row), ('recovery-after-malformed-workbook', row),
        ('different-workbook', different), ('return-to-first-workbook', row),
    ]:
        proof['additional_attempts'].append(run_case(label, selected, runtime, environment, proof))
        publish(proof)
    successful = [attempt for attempt in proof['attempts'] + proof['additional_attempts'] if attempt['returncode'] == 0]
    assert len({attempt['telemetry_run_id'] for attempt in successful}) == len(successful)
    proof['workbook_switch_control'] = dict(
        status='disjoint_sheet_sets_and_fresh_run_ids_observed',
        original_names=names, paired_original_sha256=[row['original_sha256'], different['original_sha256']],
        scope='A-to-B-to-A native report inventories, finding sheet names and telemetry run identities; not proof against all possible browser-state leakage.',
    )
    assert len(list((ROOT / 'profiles').glob('slot-*'))) == 2
    proof.update(status='startup_abort_and_opened_excel_timeout_recovery_passed', finished=time.time())
    publish(proof)


if __name__ == '__main__':
    main()
