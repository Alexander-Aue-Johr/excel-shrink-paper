"""Qualify exact-input identity with original-only native COM full-rebuild evidence."""
import collections
import gzip
import hashlib
import json
import math
import time
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
OUTPUT = BASE / 'qualified-native-com-identities-20261201.jsonl.gz'
BINARY = '5cfde367e84ea2d1b329a406df56739fae7bdb488f12ecc69f383a51267f82cc'


class NativeSheetInventoryChanged(ValueError):
    pass


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return [json.loads(line) for line in stream]


def file_fingerprints(paths):
    result = {}
    for path in paths:
        info = Path(path).stat()
        result[str(path)] = {'bytes':info.st_size, 'mtime_ns':info.st_mtime_ns}
    return result


def control_fingerprint_paths(directory, receipt_path, report_path, row, bundle):
    paths = [Path(row['original']), Path(row['candidate']), receipt_path,
             Path(report_path), directory / 'bundle.json']
    for relative in bundle['artifacts']:
        relative_path = Path(relative)
        # The immutable bundle is hash-checked before cache reuse. Validate its
        # relative names without reopening every parent directory on every poll.
        assert not relative_path.anchor and '..' not in relative_path.parts, 'Native artifact escaped its case'
        paths.append(directory / relative_path)
    return paths


def unchanged_control(record, receipt_path, prepared_path, expected):
    if not record or not record.get('file_fingerprints'):
        return False
    prepared = json.loads(prepared_path.read_text())
    row = expected[prepared['name']]
    if (record['original_sha256'], record['candidate_sha256']) != (row['original_sha256'], row['candidate_sha256']):
        return False
    bundle_path = prepared_path.parent / 'bundle.json'
    if digest(bundle_path) != record['bundle_sha256']:
        return False
    bundle = json.loads(bundle_path.read_text())
    dependencies = control_fingerprint_paths(prepared_path.parent, receipt_path,
                                             record['report'], row, bundle)
    if set(record['file_fingerprints']) != {str(path) for path in dependencies}:
        return False
    if file_fingerprints(dependencies) != record['file_fingerprints']:
        return False
    return (digest(receipt_path) == record['receipt_sha256']
            and digest(record['report']) == record['report_sha256'])


def metrics_agree(left, right):
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(metrics_agree(left[key], right[key]) for key in left)
    if isinstance(left, float) and isinstance(right, float):
        # PowerShell and Rust JSON round-trips can differ by one timing ULP.
        return math.isclose(left, right, rel_tol=1e-14, abs_tol=1e-12)
    return left == right



def verify_response_metrics(response, measurements, directory, response_path):
    """Keep renderer metrics exact; corroborate the pool's separate retry annotation."""
    assert response['success'] is True
    if metrics_agree(response['metrics'], measurements):
        return []
    assert type(measurements.get('startup_retries')) is int
    assert measurements['startup_retries'] == 1
    renderer_metrics = {key:value for key,value in measurements.items() if key != 'startup_retries'}
    assert metrics_agree(response['metrics'], renderer_metrics)
    runtime = directory / 'runtime'
    aggregate = runtime / 'excel-open-metrics.json'
    assert metrics_agree(json.loads(aggregate.read_text()), measurements)
    responses = list(runtime.glob('*/response.json'))
    failures = [path for path in responses if path != response_path]
    assert len(responses) == 2 and len(failures) == 1
    failed = json.loads(failures[0].read_text())
    assert failed['success'] is False
    assert failed['kind'] == 'excel_automation_failed'
    assert failed['hresult'] == -2147023170
    if failed['phase'] == 'opening workbook':
        assert '$excel.AutomationSecurity = 3' in failed['error_position']
    else:
        assert failed['phase'] == 'closing workbook'
        assert '$workbook.Close($false)' in failed['error_position']
        failed_state = failures[0].parent / 'calculation-state.json'
        calculation = json.loads(failed_state.read_text())
        assert calculation['stage'] == 'full_rebuild_returned' and calculation['state'] == 0
        assert failed['excel_pid'] != measurements['excel_pid']

    assert failed['id'] != response['id']
    failure_copy = runtime / 'excel-open-failure.json'
    assert json.loads(failure_copy.read_text()) == failed
    artifacts = [aggregate, failures[0], failure_copy]
    if failed['phase'] == 'closing workbook':
        artifacts.append(failed_state)
    return artifacts


def sheet_declarations(path):
    import zipfile
    with zipfile.ZipFile(path) as archive:
        workbook = ET.fromstring(archive.read('xl/workbook.xml'))
        relationships = ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
    kinds = {item.attrib['Id']:item.attrib['Type'].rsplit('/', 1)[-1]
             for item in relationships}
    namespace = {'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    result = []
    for sheet in workbook.find('m:sheets', namespace):
        relationship = sheet.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        result.append({'name':sheet.attrib['name'], 'state':sheet.attrib.get('state', 'visible'),
                       'kind':kinds.get(relationship, 'unresolved')})
    return result


def root_inputs(root, receipt):
    if 'input' in receipt:
        return [receipt['input']]
    path = Path(receipt['inputs_manifest'])
    assert digest(path) == receipt['inputs_manifest_sha256']
    return json.loads(path.read_text())


def qualify_prepared(root, receipt_path, receipt, prepared_path, expected):
    prepared = json.loads(prepared_path.read_text())
    row = expected[prepared['name']]
    source_hash = row['original_sha256']
    assert source_hash == row['candidate_sha256'] == prepared['source_sha256']
    assert prepared['operation'] == 'excel-rebuild' and prepared['full_rebuild'] is True
    assert prepared['producer_sha256'] == receipt['binary_sha256']
    measurements = prepared['measurements']
    assert measurements['calculation'] == 'automatic_full_rebuild_then_manual_save'
    assert measurements['phase_seconds']['full calculation rebuild'] >= 0
    assert measurements['phase_seconds']['saving XLSX conversion'] >= 0
    directory = prepared_path.parent
    frozen = directory / 'source.xlsx'
    converted = directory / prepared['baseline']['file']
    assert converted.resolve().is_relative_to(directory.resolve())
    assert digest(row['original']) == digest(row['candidate']) == digest(frozen) == source_hash
    assert digest(converted) == prepared['baseline']['sha256']
    states = list(directory.glob('runtime/*/calculation-state.json'))
    successful = [path for path in states
                  if json.loads((path.parent / 'response.json').read_text()).get('success') is True]
    assert len(successful) == 1, 'Expected exactly one successful native attempt'
    state_path = successful[0]
    calculation = json.loads(state_path.read_text())
    assert calculation['stage'] in ('full_rebuild_returned', 'waiting_for_calculation')
    assert calculation['state'] == 0
    response_path = state_path.parent / 'response.json'
    response = json.loads(response_path.read_text())
    retry_artifacts = verify_response_metrics(response, measurements, directory, response_path)
    assert response['environment']['window_mode'] == 'owned-private-desktop'
    assert response['environment']['excel_sha256'] == '424a6a44e4f991ffc4053f61b1a6c7eded47bbc7f3ecb7f3ef0c9b238d118e52'
    original_sheets = sheet_declarations(frozen)
    converted_sheets = sheet_declarations(converted)
    if original_sheets != converted_sheets:
        raise NativeSheetInventoryChanged(json.dumps({'original':original_sheets,'saved':converted_sheets}))
    artifacts = {}
    for path in [prepared_path, frozen, converted, state_path, response_path, *retry_artifacts]:
        artifacts[path.relative_to(directory).as_posix()] = {
            'bytes':path.stat().st_size, 'sha256':digest(path)}
    proof = {'schema':'native-original-com-identity-control-v1',
             'input_identity_sha256':source_hash, 'native_original_opening_and_rebuild_verified':True,
             'paired_pixel_comparison_performed':False, 'researcher_reviewed':False,
             'original_sheet_declarations':original_sheets,
             'converted_sheet_declarations':converted_sheets,
             'native_environment':response['environment'],
             'preparation_recipe':'owned-private-desktop/open-readonly/full-rebuild-calculation-done/save-as-xlsx',
             'shared_editing_removed':measurements.get('shared_editing_removed'),
             'producer_sha256':receipt['binary_sha256'],
             'scope':'Exact original/candidate input bytes; original-only native control. No paired pixel comparison.'}
    if retry_artifacts:
        proof['startup_retry_count'] = measurements['startup_retries']
    proof_path = directory / 'native-identity-control.json'
    payload = json.dumps(proof, indent=2)
    if proof_path.exists():
        assert proof_path.read_text() == payload
    else:
        proof_path.write_text(payload)
    bundle_path = directory / 'bundle.json'
    bundle = {'schema':'native-original-com-identity-bundle-v1', 'artifacts':artifacts,
              'report':proof_path.name, 'report_sha256':digest(proof_path)}
    payload = json.dumps(bundle, indent=2)
    if bundle_path.exists():
        assert bundle_path.read_text() == payload
    else:
        bundle_path.write_text(payload)
    return {'status':'input_identity_and_native_original_rebuild_verified',
            'verified_at':time.time(), 'corpus':row['corpus'], 'name':row['name'],
            'original_sha256':source_hash, 'candidate_sha256':source_hash,
            'receipt':str(receipt_path), 'receipt_sha256':digest(receipt_path),
            'report':str(proof_path), 'report_sha256':digest(proof_path),
            'bundle_sha256':digest(bundle_path), 'native_adapter':'com_original_full_rebuild',
            'capture_policy':'exact-input-identity/native-com-full-rebuild-saveas-v1',
            'native_original_opening_and_rebuild_verified':True,
            'paired_pixel_comparison_performed':False, 'researcher_reviewed':False,
            'native_batch_returncode':receipt['returncode'],
            'file_fingerprints':file_fingerprints(control_fingerprint_paths(
                directory, receipt_path, proof_path, row, bundle)),
            'scope':proof['scope']}


def run():
    previous = {(r['corpus'],r['name']):r for r in rows(OUTPUT)} if OUTPUT.exists() else {}
    roots = [WORK/'chart-only-identity-native-pilot-20261201',
             WORK/'chart-only-identity-native-remaining87-20261201',
             *sorted(WORK.glob('identity-com-native-*-20261201'))]
    records = []
    unresolved = []
    allowed_binaries = {BINARY}
    monitor_manifest = BASE / 'identity-opening-monitor-runtime-v2-20261201.json'
    if monitor_manifest.exists():
        monitor = json.loads(monitor_manifest.read_text())
        if monitor['admission_status'] == 'qualified_for_original_only_exact_identity_controls':
            allowed_binaries.add(monitor['binary_sha256'])
    for recovery_version in ['v3', 'v4']:
        recovery_manifest = BASE / f'identity-owned-recovery-runtime-{recovery_version}-20261201.json'
        if recovery_manifest.exists():
            recovery = json.loads(recovery_manifest.read_text())
            if recovery['admission_status'] == 'qualified_for_original_only_exact_identity_controls':
                proof_path = Path(recovery['qualification_proof'])
                assert proof_path.parent == BASE
                assert digest(proof_path) == recovery['qualification_proof_sha256']
                assert json.loads(proof_path.read_text())['binary_sha256'] == recovery['binary_sha256']
                allowed_binaries.add(recovery['binary_sha256'])
    for root in roots:
        receipt_path = root / 'receipt.json'
        if not receipt_path.exists():
            continue
        receipt = json.loads(receipt_path.read_text())
        assert receipt['job_counters']['active_processes'] == 0
        assert receipt['binary_sha256'] in allowed_binaries
        assert receipt['paired_pixel_comparison_performed'] is False
        inputs = root_inputs(root, receipt)
        expected = {row['name']:row for row in inputs}
        prepared_paths = list((root/'rebuild').glob('input-*/prepared.json'))
        prepared_names = {json.loads(path.read_text())['name'] for path in prepared_paths}
        assert len(prepared_names) == len(prepared_paths) and prepared_names <= expected.keys()
        for directory in (root/'rebuild').glob('input-*'):
            if (directory/'prepared.json').exists():
                continue
            failure = directory/'failed.json'
            if failure.exists():
                detail = json.loads(failure.read_text())
                unresolved.append({'name':detail['name'],'status':'native_original_rebuild_failed',
                                   'failure':str(failure),'failure_sha256':digest(failure),
                                   'error':detail['error']})
        for name in expected.keys()-prepared_names:
            if not any(item['name']==name for item in unresolved):
                unresolved.append({'name':name,'status':'no_completed_native_original_control',
                                   'batch':str(root)})
        for path in prepared_paths:
            name = json.loads(path.read_text())['name']
            row = expected[name]
            old = previous.get((row['corpus'],name))
            if unchanged_control(old,receipt_path,path,expected):
                records.append(old)
                continue
            try:
                record = qualify_prepared(root, receipt_path, receipt, path, expected)
            except NativeSheetInventoryChanged as error:
                unresolved.append({'name':json.loads(path.read_text())['name'],
                                   'status':'native_original_saved_sheet_inventory_changed',
                                   'prepared':str(path),'error':str(error)})
                continue
            old = previous.get((record['corpus'],record['name']))
            if old and all(old[key] == record[key] for key in ['receipt_sha256','report_sha256','bundle_sha256']):
                record['verified_at'] = old['verified_at']
            records.append(record)
    assert len({(r['corpus'],r['name']) for r in records}) == len(records)
    temporary = OUTPUT.with_suffix('.pending')
    with gzip.open(temporary,'wt',encoding='utf-8') as stream:
        for row in records:
            stream.write(json.dumps(row)+'\n')
    temporary.replace(OUTPUT)
    summary = {'updated':time.time(), 'verified_workbooks':len(records),
               'corpora':dict(collections.Counter(r['corpus'] for r in records)),
               'native_adapter':'com_original_full_rebuild', 'paired_pixel_comparison_performed':False,
               'output':str(OUTPUT), 'unresolved_controls':unresolved,
               'incremental_scope':'Unchanged receipt/report/bundle and source/artifact file fingerprints retain the first full-hash verification time; changed files require full requalification.'}
    (BASE/'qualified-native-com-identities-20261201-summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps({key:value for key,value in summary.items() if key!='unresolved_controls'} | {'unresolved_controls':len(unresolved)}),flush=True)


if __name__ == '__main__':
    run()
