"""Qualify additive native worksheet metadata against frozen native controls."""
import hashlib
import json
import time
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
ROOT = Path('G:/deltasieve-work/post-icde2027/native-worksheet-inventory-v74-controls4-20261202')

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def main():
    manifest_path = BASE / 'runtime-native-worksheet-inventory-v74-20261202.json'
    manifest = read(manifest_path)
    runtime = Path(manifest['runtime'])
    assert sha(runtime / 'deltasieve.exe') == manifest['binary_sha256']
    preparation = read(ROOT.parent / 'native-worksheet-inventory-v74-fixtures-20261202/preparation.json')
    assert sha(manifest_path) == preparation['manifest_sha256']
    old = Path('D:/DSV2/runtime-full-grid-preflight-v72-20261202')
    changed, unchanged = [], 0
    for path in (old / 'office-capture').rglob('*'):
        if path.is_file():
            relative = path.relative_to(old)
            if sha(path) == sha(runtime / relative):
                unchanged += 1
            else:
                changed.append(str(relative).replace('\\', '/'))
    assert changed == ['office-capture/web/targeted-diagnosis.js'], changed
    entries = []
    for row in preparation['rows']:
        case = ROOT / f"case-{row['queue_index']}"
        receipt = read(case / 'receipt.json')
        report = read(case / 'retained/report.json')
        bundle = read(case / 'retained/bundle.json')
        for variant, digest in [('original', 'original_sha256'), ('sheetshrink', 'sheetshrink_sha256')]:
            assert sha(row[variant]) == row[digest] == receipt[digest]
        for phase in ('native', 'retention'):
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
        assert receipt['binary_hashes'][str(runtime / 'deltasieve.exe')] == manifest['binary_sha256']
        files = {'report.json': bundle['report'], **bundle['images'], **bundle['artifacts']}
        for relative, expected in files.items():
            path = case / 'retained' / relative
            assert path.stat().st_size == expected['bytes'] and sha(path) == expected['sha256']
        inventories = report['native_worksheet_inventories']
        assert set(inventories) == {'O', 'SD'}
        for lane, record in inventories.items():
            assert record['excel_pid'] == report['excel_pids'][lane]
            assert record['stage'] == 'after_open_before_save'
            inventory = record['inventory']
            assert inventory['complete'] and inventory['version'] == 1
            assert inventory['collection'] == 'Excel.Workbook.worksheets'
            assert inventory['count'] == len(inventory['items'])
            items = {item['name']: item for item in inventory['items']}
            if row['queue_index'] == 998471:
                assert len(items) == 6
                assert items['EmptyHidden']['used_range']['is_null'] is True
                assert items['EmptyHidden']['drawing_objects'] == {'shapes': 0, 'charts': 0}
                for name in ('FormattedHidden', 'OccupiedHidden'):
                    assert items[name]['used_range']['is_null'] is False
                    assert items[name]['used_range']['includes_formatting'] is True
                assert items['DrawnHidden']['used_range']['is_null'] is True
                assert items['DrawnHidden']['drawing_objects']['shapes'] == 1
                assert items['HiddenNotInspected']['used_range'] is None
                assert items['HiddenNotInspected']['drawing_objects'] is None
            if row['queue_index'] == 998472:
                expected = row['expectations']['real_declaration_record']
                audit_path = Path(expected['source_audit'])
                assert sha(audit_path) == expected['source_audit_sha256']
                variant = 'original' if lane == 'O' else 'candidate'
                sources = [entry for entry in read(audit_path)['entries'] if entry['source_sha256'] == row['original_sha256' if lane == 'O' else 'sheetshrink_sha256']]
                assert len(sources) == 1
                source = sources[0]
                assert sha(source['native_opened']) == source['native_opened_sha256']
                com_items = source['native_inventory']['worksheets']['items']
                assert [(i['name'], i['position']) for i in inventory['items']] == [(i['name'], i['index'] - 1) for i in com_items]
                visibility = {-1: 'Visible', 0: 'Hidden', 2: 'VeryHidden'}
                assert [i['visibility'] for i in inventory['items']] == [visibility[i['native_visibility_value']] for i in com_items]
                for name in expected['declaration_names']:
                    item = items[name]
                    assert item['visibility'] == 'VeryHidden'
                    assert item['used_range'] == {'address': None, 'includes_formatting': True, 'is_null': True}
                    assert item['drawing_objects'] == {'shapes': 0, 'charts': 0}
        expected_differences = 1 if row['queue_index'] == 998473 else 0
        assert receipt['differences'] == expected_differences
        if row['queue_index'] in (998473, 998474):
            assert receipt['capture_counts']['OR'] > 0 and receipt['capture_counts']['SDR'] > 0
        entries.append({'index': row['queue_index'], 'name': row['name'], 'receipt_sha256': sha(case / 'receipt.json'), 'bundle_sha256': sha(case / 'retained/bundle.json'), 'report_sha256': sha(case / 'retained/report.json'), 'differences': receipt['differences']})
    proof_path = BASE / 'native-worksheet-inventory-v74-native-qualification-proof-20261202.json'
    proof = {'at': time.time(), 'status': 'qualified_additive_metadata', 'binary_sha256': manifest['binary_sha256'], 'manifest_sha256': sha(manifest_path), 'unchanged_runtime_assets': unchanged, 'changed_runtime_assets': changed, 'controls': entries, 'scope': 'Actual native worksheet metadata, format-only occupancy and drawing-object counterexamples verified. Independent COM names/order/visibility agree on real unbound declarations. Existing capture verdicts retained. No capture omission, automatic declaration coverage admission, researcher review, or 48-hour stability claim.'}
    proof_path.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    admission = {'status': 'qualified_for_local_production', 'at': time.time(), 'build_manifest_sha256': sha(manifest_path), 'binary_sha256': manifest['binary_sha256'], 'qualification_proof': str(proof_path), 'qualification_proof_sha256': sha(proof_path), 'capture_policy': manifest['capture_policy'], 'scope': proof['scope']}
    (BASE / 'runtime-native-worksheet-inventory-v74-admission-20261202.json').write_text(json.dumps(admission, indent=2), encoding='utf-8')
    print(json.dumps(proof, indent=2))

if __name__ == '__main__':
    main()
