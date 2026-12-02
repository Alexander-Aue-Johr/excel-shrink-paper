import gzip, json, time, copy
from pathlib import Path
from native_assignment_release import load_release, digest
b = Path(__file__).parent
root = Path('G:\\deltasieve-work\\post-icde2027')
names = [('production-v74-worker1-batch0003-next200-20261201', 1796208131.9402196), ('production-v74-worker2-batch0003-next200-20261201', 1796208726.5613945), ('production-v74-worker3-batch0003-next200-20261201', 1796200758.2290149), ('production-v74-worker4-batch0006-next200-20261201', 1796211014.3011053), ('production-v74-worker5-batch0004-next200-20261201', 1796202807.393174), ('production-v74-worker6-batch0004-next200-20261201', 1796202965.3570218)]
checks = []
for name, birth in names:
    q = b / (name + '-queue.jsonl.gz')
    sp = b / (name + '-state.json')
    s = json.loads(sp.read_text())
    with gzip.open(q, 'rt', encoding='utf-8') as f:
        rows = list(map(json.loads, f))
    last = max((x['queue_index'] for x in rows if x['queue_index'] < s['next_queue_index'])) if s['status'] == 'stopped_at_boundary' else s['last_queue_index']
    receipt = root / name / f'case-{last:06d}/receipt.json'
    r = json.loads(receipt.read_text())
    suffix = [x for x in rows if x['queue_index'] > last]
    assert suffix
    proof = {'created': time.time(), 'status': 'verified_unattempted_assignments_released', 'queue': str(q), 'state': str(sp), 'terminal_receipt': str(receipt), 'controller_pid': s['controller_pid'], 'controller_birth': birth, 'batch_directory': str(root / name), 'released_rows': suffix, 'queue_sha256': digest(q), 'state_sha256': digest(sp), 'terminal_receipt_sha256': digest(receipt), 'scope': 'Exactly unattempted suffix only. Failed or completed attempts are not released.'}
    if r.get('native') is None:
        resource = receipt.parent / 'native-resource-stop.json'
        proof.update(resource_stop_receipt=str(resource), resource_stop_receipt_sha256=digest(resource))
    p = b / (name + '-unattempted-release-20261202.json')
    assert not p.exists()
    p.write_text(json.dumps(proof, indent=2))
    _, released = load_release(p)
    checks.append({'proof': str(p), 'status': s['status'], 'released': len(released), 'first': min(released), 'last': max(released)})
load_release(b / 'case12212-verified-unattempted-assignment-release-20261202.json')
base = json.loads(Path(checks[0]['proof']).read_text())
negative = []
for label, change in [('wrong_owner', lambda x: x.update(controller_pid=-1)), ('changed_receipt', lambda x: x.update(terminal_receipt_sha256='0' * 64)), ('incomplete_suffix', lambda x: x.update(released_rows=x['released_rows'][1:]))]:
    bad = copy.deepcopy(base)
    change(bad)
    p = b / ('release-negative-' + label + '-20261202.json')
    p.write_text(json.dumps(bad))
    try:
        load_release(p)
    except (ValueError, KeyError):
        negative.append(label)
    else:
        raise AssertionError(label + ' accepted')
proof = {'created': time.time(), 'status': 'passed', 'real_stopped_batches': checks, 'prior_release_compatible': True, 'negative_rejections': negative, 'helper_sha256': digest(b / 'native_assignment_release.py')}
(b / 'stopped-suffix-release-checks-20261202.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof, indent=2))
