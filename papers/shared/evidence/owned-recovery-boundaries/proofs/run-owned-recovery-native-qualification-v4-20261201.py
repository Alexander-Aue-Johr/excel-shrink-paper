"""Exercise the isolated helper with normal and failed-then-successful native inputs."""
import gzip
import hashlib
import importlib.util
import json
import pathlib
import shutil
import time

BASE = pathlib.Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = pathlib.Path('G:/deltasieve-work/post-icde2027')
spec = importlib.util.spec_from_file_location('runner', BASE / 'run-native-com-identity-batch-20261201.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
manifest_path = BASE / 'identity-owned-recovery-runtime-v4-20261201.json'
manifest = json.loads(manifest_path.read_text())
assert manifest['admission_status'] == 'isolated_native_qualification_pending'
binary = pathlib.Path(manifest['runtime']) / 'excel-rebuild.exe'
assert runner.digest(binary) == manifest['binary_sha256']


def read_rows(path):
    with gzip.open(path, 'rt') as stream:
        return [json.loads(line) for line in stream]


inventory = {(row['corpus'], row['name']): row for row in read_rows(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz')}
verified = read_rows(BASE / 'qualified-native-com-identities-20261201.jsonl.gz')
verified += read_rows(BASE / 'qualified-native-identities-20261201.jsonl.gz')
selected = []
for corpus in ['enron', 'datagov', 'destatis']:
    candidates = [row for row in verified if row['corpus'] == corpus]
    seen = set()
    for row in candidates:
        key = (corpus, row['name'])
        if key in seen:
            continue
        actual = inventory[key]
        if actual['original_sha256'] != actual['sheetshrink_sha256']:
            continue
        selected.append(actual)
        seen.add(key)
        if len(seen) == 2:
            break
    assert len(seen) == 2
failure = inventory[('enron', '0e55bc42afbe7eb5801dbb38bb12f2cadcb2fd2774fdc6b6c30655d4109b94b5.xlsx')]


def run_control(name, inputs):
    root = WORK / name
    assert not root.exists()
    root.mkdir()
    (root / 'inputs').mkdir()
    (root / 'temp').mkdir()
    frozen = []
    for filename, row in inputs:
        assert runner.digest(pathlib.Path(row['original'])) == row['original_sha256']
        target = root / 'inputs' / filename
        shutil.copyfile(row['original'], target)
        assert runner.digest(target) == row['original_sha256']
        frozen.append({'name': filename, 'corpus_name': row['name'], 'corpus': row['corpus'],
                       'original_sha256': row['original_sha256']})
    started = time.time()
    code, counters = runner.run_native(root, binary, frozen, BASE / (name + '-state.json'), started)
    receipt = {'started': started, 'finished': time.time(), 'returncode': code,
               'job_counters': counters, 'binary_sha256': manifest['binary_sha256'],
               'inputs': frozen, 'runtime_manifest_sha256': runner.digest(manifest_path),
               'scope': 'Isolated original-only lifecycle controls. Not paired visual coverage.'}
    (root / 'receipt.json').write_text(json.dumps(receipt, indent=2))
    print(json.dumps({'control': name, 'returncode': code, 'active_processes': counters['active_processes']}), flush=True)
    return receipt


normal = run_control('owned-recovery-native-normal-v4-20261201',
                     [(row['name'], row) for row in selected])
assert normal['returncode'] == 0 and normal['job_counters']['active_processes'] == 0
fault = run_control('owned-recovery-native-open-failure-v4-20261201',
                    [('00-known-opening-failure.xlsx', failure), ('01-valid-after-failure.xlsx', selected[0])])
assert fault['job_counters']['active_processes'] == 0
(BASE / 'owned-recovery-native-qualification-v4-attempts-20261201.json').write_text(json.dumps({
    'normal': normal, 'failed_then_successful': fault,
    'scope': 'Qualification still requires prepared artifacts, expected failure and cleanup-identity verification.',
}, indent=2))
