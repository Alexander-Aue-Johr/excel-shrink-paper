"""Verify the closed B control and finish A-to-B-to-A in the same profile pool."""
import copy
import gzip
import importlib.util
import json
import time
from pathlib import Path

BASE = Path(__file__).parent
SOURCE = BASE / 'native94-abort-timeout-recovery-proof-1159-20261203.json'
OUTPUT = BASE / 'native94-fault-sequence-proof-1164-20261203.json'
spec = importlib.util.spec_from_file_location('fixture', BASE / 'test-native94-abort-timeout-recovery-1159-20261203.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def verify_successful_report(attempt):
    root = fixture.ROOT / attempt['label']
    report_path = root / 'report.json'
    assert fixture.faults.bounded.native.digest(report_path) == attempt['report_sha256']
    report = fixture.read(report_path)
    findings = [item for comparison in report['comparisons'] for item in comparison['findings']]
    assert findings
    assert all(item['pixels_compared'] and not any(item.get(key, False) for key in (
        'pixels_differ', 'geometry_differs', 'rendering_differs',
        'blank_margin_ignored', 'capture_extent_ignored', 'empty_geometry_ignored',
    )) for item in findings)
    assert report['workbook_inventory']['original_sha256'] == attempt['original_sha256']


def main():
    assert not OUTPUT.exists()
    original = fixture.read(SOURCE)
    assert original['harness_sha256'] == fixture.faults.bounded.native.digest(Path(fixture.__file__))
    assert [item['label'] for item in original['attempts']] == [
        'startup-abort', 'recovery-after-startup-abort', 'opened-excel-timeout', 'recovery-after-timeout',
    ]
    assert [item['label'] for item in original['additional_attempts']] == [
        'malformed-workbook', 'recovery-after-malformed-workbook',
    ]
    prefix = original['attempts'] + original['additional_attempts']
    assert [item['returncode'] for item in prefix] == [124, 0, 1, 0, 1, 0]
    assert all(item['job_counters']['active_processes'] == 0 for item in prefix)
    for item in prefix:
        if item['returncode'] == 0:
            verify_successful_report(item)
    certificate = original['attempts'][0]['owned_job_exit_certificate']
    assert fixture.faults.bounded.native.digest(Path(certificate['path'])) == certificate['sha256']

    b = copy.deepcopy(original['last_closed_execution'])
    assert b['label'] == 'different-workbook' and b['returncode'] == 0
    assert b['job_counters']['active_processes'] == 0
    names = ['Congress Run Taxa Data Final_81a3feb23ce5.xlsx', 'Chemical_Canister_final_cc1ae818bee1.xlsx']
    inventory = BASE / 'all-corpus-validation-inventory-hidden-row-v90-staged-1020-20261203.jsonl.gz'
    with gzip.open(inventory, 'rt', encoding='utf-8') as stream:
        rows = {row['name']: row for row in map(json.loads, stream) if row['name'] in names}
    assert set(rows) == set(names)
    first, second = (rows[name] for name in names)
    for row in rows.values():
        for key in ('original', 'sheetshrink'):
            assert fixture.faults.bounded.native.digest(Path(row[key])) == row[key + '_sha256']
    assert b['command'][b['command'].index('-Original') + 1] == second['original']
    assert b['command'][b['command'].index('-Default') + 1] == second['sheetshrink']
    report_path = fixture.ROOT / 'different-workbook/report.json'
    report = fixture.read(report_path)
    telemetry_path = report_path.with_name('telemetry.json')
    telemetry = fixture.read(telemetry_path)
    assert report['workbook_inventory']['original_sha256'] == second['original_sha256']
    assert {sheet['name'] for sheet in report['workbook_inventory']['sheets']} == {'Sheet1'}
    assert not any(comparison['findings'] for comparison in report['comparisons'])
    assert all(value == 0 for value in report['capture_counts'].values())
    assert telemetry['workbook'] == second['name'] and telemetry['candidate_count'] == 0
    for lane in telemetry['lanes']:
        assert not lane['recent_captures'] and lane['captures_done'] == 0
        assert lane['current_sheet'] in (None, 'Sheet1')
        if lane['id'] in ('CP', 'CPR'):
            assert lane['lifecycle'] == 'unavailable' and lane['pid'] is None
            assert lane['captures_total'] is None
        else:
            assert lane['id'] in ('O', 'SD', 'OR', 'SDR')
            assert lane['captures_total'] == 0 and lane['lifecycle'] == 'closed'
    b.update(
        report_sha256=fixture.faults.bounded.native.digest(report_path),
        telemetry_sha256=fixture.faults.bounded.native.digest(telemetry_path),
        original_sha256=second['original_sha256'], telemetry_run_id=telemetry['run_id'],
        capture_counts=report['capture_counts'], observed_sheet_names=['Sheet1'],
        profile_slots=sorted(path.name for path in (fixture.ROOT / 'profiles').glob('slot-*')),
    )
    proof = copy.deepcopy(original)
    proof.update(status='finishing_independently_verified_state_control',
                 prefix_proof=str(SOURCE), prefix_proof_sha256=fixture.faults.bounded.native.digest(SOURCE),
                 correction='Disabled CP lanes have null capture totals. Participating lanes correctly have zero; no stale A captures appeared in B.')
    proof['additional_attempts'].append(b)
    fixture.PROOF = OUTPUT
    fixture.publish(proof)
    manifest = fixture.read(BASE / 'runtime-png-partition-v94-1005-20261203.json')
    runtime = Path(manifest['runtime'])
    for name, identity in manifest['files'].items():
        assert fixture.faults.bounded.native.digest(runtime / name) == identity
    import os
    environment = dict(os.environ, EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(fixture.ROOT / 'profiles'),
                       EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='2', EXCEL_SHRINK_SYSTEM_RESERVE_MIB='8192',
                       EXCEL_SHRINK_CAPTURE_DIR=str(runtime / 'office-capture'),
                       TEMP=str(fixture.ROOT / 'temp'), TMP=str(fixture.ROOT / 'temp'))
    result = fixture.run_case('return-to-first-workbook', first, runtime, environment, proof)
    proof['additional_attempts'].append(result)
    all_attempts = proof['attempts'] + proof['additional_attempts']
    successful = [item for item in all_attempts if item['returncode'] == 0]
    assert len({item['telemetry_run_id'] for item in successful}) == len(successful)
    assert len(all_attempts) == 8 and all(item['job_counters']['active_processes'] == 0 for item in all_attempts)
    assert sorted(path.name for path in (fixture.ROOT / 'profiles').glob('slot-*')) == ['slot-000', 'slot-001']
    assert not list((fixture.ROOT / 'profiles').glob('slot-*/in-use'))
    proof.update(status='native_fault_sequence_and_workbook_switch_verified', finished=time.time(),
                 scope='Eight actual native attempts in one two-profile pool, including startup abort, timeout, malformed input, recoveries and A-to-B-to-A. B was independently verified after a test assertion mishandled disabled CP null totals. No raw prefix modified. This is not a full fault matrix or48hqualification.')
    fixture.publish(proof)
    print(json.dumps(dict(status=proof['status'], attempts=len(all_attempts), profile_slots=2)))


if __name__ == '__main__':
    main()
