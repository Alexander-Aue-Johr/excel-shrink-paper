import json, time, hashlib
from pathlib import Path
from native_resource_guard import resident_hit_resource_reserve
b = Path(__file__).parent
root = Path('G:\\deltasieve-work\\post-icde2027')
positives = []
for batch, index in [('production-v74-worker1-batch0003-next200-20261201', 14599), ('production-v74-worker1-batch0003-next200-20261201', 14600), ('production-v74-worker2-batch0003-next200-20261201', 14771)]:
    p = root / batch / ('case-' + str(index).zfill(6)) / 'receipt.json'
    r = json.loads(p.read_text())
    assert resident_hit_resource_reserve(r['failure']), index
    positives.append({'receipt': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'index': index})
negatives = [{}, {'kind': 'comparison_failed', 'error': 'resident exited during opening'}, {'kind': 'comparison_failed', 'error': 'Targeted Excel blocked [name_conflict] during opening'}, {'kind': 'comparison_failed', 'error': 'Resident RAM guard: physical available unknown'}, {'kind': 'unrelated', 'error': 'Resident RAM guard: physical available 100 MiB; system commit headroom 200 MiB; required reserve 8192 MiB.'}, {'kind': 'comparison_failed', 'error': None}]
assert not any(map(resident_hit_resource_reserve, negatives))
proof = {'created': time.time(), 'status': 'passed', 'real_positive_receipts': positives, 'negative_cases': negatives, 'helper_sha256': hashlib.sha256((b / 'native_resource_guard.py').read_bytes()).hexdigest(), 'scope': 'Failure classification only. No Excel opening or attempt rerun. Future generated queues stop at the first explicit resident reserve exit; ordinary opening failures remain separate.'}
(b / 'resident-resource-guard-classification-checks-20261202.json').write_text(json.dumps(proof, indent=2))
print(json.dumps({'status': 'passed', 'real_positives': len(positives), 'negative_cases': len(negatives)}))
