"""Count closed native94 production comparisons bound to the same four-slot pool."""
import ast
import collections
import gzip
import hashlib
import json
import time
from pathlib import Path

BASE = Path(__file__).parent
POOL = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')
BINARY_SHA = '9538d8e446ceaa7036e19a35188809ef0ef48288660c78b68c1acc1e0c6677e1'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def expected_field(node):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('str', 'Path'):
        assert len(node.args) == 1 and not node.keywords
        return expected_field(node.args[0])
    assert isinstance(node, ast.Subscript)
    assert isinstance(node.value, ast.Name) and node.value.id == 'EXPECTED'
    assert isinstance(node.slice, ast.Constant)
    return node.slice.value


def verify_package(package):
    summary_path = BASE / f'{package}-summary.json'
    summary = json.loads(summary_path.read_bytes())
    launcher = BASE / f'run-{package}.py'
    assert digest(launcher) == summary['launcher_template_sha256']
    assert summary['runtime_binary_sha256'] == BINARY_SHA
    assert Path(summary['shared_profile_pool']) == POOL and summary['profile_slot_limit'] == 4
    tree = ast.parse(launcher.read_text())
    definitions = [node.value for node in tree.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'environment' for target in node.targets)]
    assert len(definitions) == 1
    call = definitions[0]
    assert isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == 'dict'
    values = {item.arg: item.value for item in call.keywords}
    assert expected_field(values['EXCEL_SHRINK_WEBVIEW_PROFILE_POOL']) == 'shared_profile_pool'
    assert expected_field(values['EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY']) == 'profile_slot_limit'
    return dict(summary_sha256=digest(summary_path), launcher_sha256=digest(launcher))


def main():
    source = BASE / 'native-v90-record-union-1127-20261203.jsonl.gz'
    packages = {}
    admitted = {}
    ignored = collections.Counter()
    with gzip.open(source, 'rt', encoding='utf-8') as stream:
        for record in map(json.loads, stream):
            path = Path(record['receipt'])
            package = path.parent.parent.name
            if not package.startswith('production-v94-'):
                ignored['other_runtime_or_nonproduction'] += 1
                continue
            assert digest(path) == record['receipt_sha256']
            receipt = json.loads(path.read_bytes())
            if not all(receipt.get(phase, {}).get('returncode') == 0
                       and receipt[phase]['job_counters']['active_processes'] == 0
                       for phase in ('native', 'retention')):
                ignored['not_two_closed_successful_phases'] += 1
                continue
            assert set(receipt['binary_hashes'].values()) == {BINARY_SHA}
            assert digest(record['report']) == record['report_sha256']
            assert digest(Path(record['report']).with_name('bundle.json')) == record['bundle_sha256']
            if package not in packages:
                packages[package] = verify_package(package)
            admitted[record['receipt_sha256']] = dict(
                corpus=record['corpus'], name=record['name'], receipt=str(path),
                receipt_sha256=record['receipt_sha256'], package=package,
                started=receipt['started'], finished=receipt['finished'],
                original_sha256=record['original_sha256'], candidate_sha256=record['candidate_sha256'],
            )
    books = {(item['corpus'], item['name']) for item in admitted.values()}
    assert len(books) > 128
    assert sorted(path.name for path in POOL.glob('slot-*')) == [f'slot-{i:03}' for i in range(4)]
    proof = dict(at=time.time(), status='more_than128_closed_native94_books_in_four_slot_configuration_verified',
                 source=str(source), source_sha256=digest(source), binary_sha256=BINARY_SHA,
                 pool=str(POOL), configured_slots=4, closed_executions=len(admitted),
                 distinct_workbooks=len(books), ignored=dict(ignored), packages=packages,
                 executions=list(admitted.values()),
                 scope='Fresh hashes bind closed actual native/retention receipts and their production launcher configuration. More than128 distinct workbooks used the same configured four-slot pool. Pixel assets are not re-admitted here. This is not a continuous48hproof or universal state-leakage claim.')
    output = BASE / 'native94-profile-reuse-proof-1171-20261203.json'
    with output.open('x') as stream:
        json.dump(proof, stream, indent=2)
    print(json.dumps({key: proof[key] for key in ('status', 'closed_executions', 'distinct_workbooks', 'configured_slots')}))


if __name__ == '__main__':
    main()
