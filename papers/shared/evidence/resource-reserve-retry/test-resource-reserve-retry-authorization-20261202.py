"""Check retry authorization against real closed resource failures and counterexamples."""
import copy
import importlib.util
import json
import time
from pathlib import Path

from native_assignment_release import digest, load_resource_retry

BASE = Path(__file__).parent
WORK = Path('G:/deltasieve-work/post-icde2027')
source_batches = [
    ('production-v74-worker1-batch0003-next200-20261201', 14599),
    ('production-v74-worker1-batch0003-next200-20261201', 14600),
    ('production-v74-worker2-batch0003-next200-20261201', 14771),
]
verified = []
for batch, index in source_batches:
    receipt = WORK / batch / f'case-{index:06d}/receipt.json'
    closed = BASE / f'{batch}-unattempted-release-20261202.json'
    proof = {
        'created': time.time(),
        'status': 'verified_resource_reserve_retry',
        'receipt': str(receipt),
        'receipt_sha256': digest(receipt),
        'closed_batch_release_proof': str(closed),
        'closed_batch_release_proof_sha256': digest(closed),
        'scope': 'Permit a new attempt only; preserve the interrupted attempt and its evidence.',
    }
    path = BASE / f'resource-reserve-retry-{index:06d}-20261202.json'
    assert not path.exists()
    path.write_text(json.dumps(proof, indent=2))
    queue, indices, identity = load_resource_retry(path)
    assert indices == {index}
    verified.append({'proof': str(path), 'identity': identity, 'prior_index': index})

negative_proofs = []
first = json.loads(Path(verified[0]['proof']).read_text())
changed_hash = copy.deepcopy(first)
changed_hash['receipt_sha256'] = '0' * 64
negative_proofs.append(('changed_receipt', changed_hash))
foreign_batch = copy.deepcopy(first)
foreign_closed = Path(verified[-1]['proof'])
foreign = json.loads(foreign_closed.read_text())
for key in ('closed_batch_release_proof', 'closed_batch_release_proof_sha256'):
    foreign_batch[key] = foreign[key]
negative_proofs.append(('foreign_batch', foreign_batch))
ordinary = copy.deepcopy(first)
batch = 'production-v74-worker5-batch0004-next200-20261201'
receipt = WORK / batch / 'case-014177/receipt.json'
closed = BASE / f'{batch}-unattempted-release-20261202.json'
ordinary.update(receipt=str(receipt), receipt_sha256=digest(receipt),
                closed_batch_release_proof=str(closed),
                closed_batch_release_proof_sha256=digest(closed))
negative_proofs.append(('ordinary_name_conflict', ordinary))
rejected = []
for label, proof in negative_proofs:
    path = BASE / f'resource-retry-negative-{label}-20261202.json'
    path.write_text(json.dumps(proof, indent=2))
    try:
        load_resource_retry(path)
    except ValueError:
        rejected.append(label)
    else:
        raise AssertionError(f'Unsafe retry accepted: {label}')

result = {
    'created': time.time(),
    'status': 'passed',
    'verified_resource_retries': verified,
    'rejected': rejected,
    'helper_sha256': digest(BASE / 'native_assignment_release.py'),
    'scope': 'Authorization checks only. No new native execution, result admission or old evidence deletion.',
}
(BASE / 'resource-reserve-retry-authorization-checks-20261202.json').write_text(
    json.dumps(result, indent=2)
)
print(json.dumps(result, indent=2))
