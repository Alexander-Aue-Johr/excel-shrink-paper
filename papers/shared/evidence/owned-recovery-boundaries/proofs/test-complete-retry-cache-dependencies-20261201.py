"""Check cache invalidation with isolated copies of the real closing-retry bundle."""
import importlib.util
import json
import pathlib
import shutil
import tempfile
import time

BASE = pathlib.Path('J:/deltasieve-work/post-icde2027/paper-aligned')
SOURCE = pathlib.Path('G:/deltasieve-work/post-icde2027/identity-com-native-batch0048-20261201/rebuild/input-000134')
spec = importlib.util.spec_from_file_location('qualifier', BASE / 'qualify-native-com-identities-20261201.py')
qualifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualifier)
results = []
with tempfile.TemporaryDirectory(prefix='complete-retry-cache-', dir=str(BASE)) as temporary:
    root = pathlib.Path(temporary)
    case = root / 'case'
    shutil.copytree(SOURCE, case)
    receipt = root / 'receipt.json'
    receipt.write_text('{"test":true}')
    original = root / 'original.xlsx'
    original.write_bytes(b'isolated cache control')
    bundle_path = case / 'bundle.json'
    bundle = json.loads(bundle_path.read_text())
    prepared = json.loads((case / 'prepared.json').read_text())
    row = {'original': str(original), 'candidate': str(original),
           'original_sha256': qualifier.digest(original),
           'candidate_sha256': qualifier.digest(original)}
    expected = {prepared['name']: row}
    report = case / 'native-identity-control.json'
    paths = qualifier.control_fingerprint_paths(case, receipt, report, row, bundle)
    originals = {path: path.read_bytes() for path in paths}
    responses = list(case.glob('runtime/*/response.json'))
    successful = next(path for path in responses if json.loads(path.read_text())['success'])
    failed = next(path for path in responses if path != successful)
    successful_state = successful.parent / 'calculation-state.json'
    aggregate = case / 'runtime/excel-open-metrics.json'
    failure_copy = case / 'runtime/excel-open-failure.json'

    def baseline_record():
        return {'original_sha256': row['original_sha256'],
                'candidate_sha256': row['candidate_sha256'], 'report': str(report),
                'receipt_sha256': qualifier.digest(receipt),
                'report_sha256': qualifier.digest(report),
                'bundle_sha256': qualifier.digest(bundle_path),
                'file_fingerprints': qualifier.file_fingerprints(paths)}

    def check(name, mutate=None, expected_acceptance=False):
        for path, data in originals.items():
            path.write_bytes(data)
        record = baseline_record()
        if mutate:
            mutate(record)
        try:
            accepted = qualifier.unchanged_control(record, receipt, case / 'prepared.json', expected)
        except AssertionError:
            accepted = False
        assert accepted == expected_acceptance, (name, accepted)
        results.append({'case': name, 'expected_accepted': expected_acceptance, 'passed': True})

    def escaping_bundle(record, relative):
        changed = json.loads(bundle_path.read_text())
        changed['artifacts'][relative] = {'sha256': '0' * 64, 'bytes': 0}
        bundle_path.write_text(json.dumps(changed))
        record['bundle_sha256'] = qualifier.digest(bundle_path)

    check('complete dependency graph', expected_acceptance=True)
    check('legacy cache omitted successful state', lambda record: record['file_fingerprints'].pop(str(successful_state)))
    check('legacy cache omitted aggregate', lambda record: record['file_fingerprints'].pop(str(aggregate)))
    check('legacy cache omitted failed response', lambda record: record['file_fingerprints'].pop(str(failed)))
    check('successful state changed', lambda record: successful_state.write_text('{"state":1}'))
    check('failed-attempt state changed', lambda record: (failed.parent / 'calculation-state.json').write_text('{"state":1}'))
    check('retry aggregate changed', lambda record: aggregate.write_text('{"startup_retries":2}'))
    check('failed response changed', lambda record: failed.write_text('{"success":true}'))
    check('failure backup changed', lambda record: failure_copy.write_text('{"changed":true}'))
    check('parent traversal rejected', lambda record: escaping_bundle(record, '../escaped.json'))
    check('absolute artifact rejected', lambda record: escaping_bundle(record, str(root / 'outside.json')))
    check('unrelated file does not invalidate evidence',
          lambda record: (case / 'unrelated-log.txt').write_text('not a scientific dependency'),
          expected_acceptance=True)

proof = {'observed': time.time(), 'tests': results,
         'scope': 'Isolated copied closing-retry artifacts only; no original validation artifact modified.',
         'qualifier_sha256': qualifier.digest(BASE / 'qualify-native-com-identities-20261201.py')}
(BASE / 'complete-retry-cache-dependency-tests-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps({'passed': len(results), 'negative': sum(not test['expected_accepted'] for test in results)}))
