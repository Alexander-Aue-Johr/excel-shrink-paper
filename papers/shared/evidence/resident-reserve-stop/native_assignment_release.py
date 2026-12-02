"""Verify a closed stopped batch before releasing only its unattempted rows."""
import gzip
import hashlib
import json
from pathlib import Path
import psutil


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_release(proof_path):
    proof = json.loads(Path(proof_path).read_text(encoding='utf-8-sig'))
    if proof['status'] != 'verified_unattempted_assignments_released':
        raise ValueError('Assignment release is not qualified')
    for key in ('queue', 'state', 'terminal_receipt'):
        if digest(proof[key]) != proof[key + '_sha256']:
            raise ValueError('Stopped-batch release source changed: ' + key)
    state = json.loads(Path(proof['state']).read_text())
    if (state['controller_pid'] != proof['controller_pid']
            or abs(state['started'] - proof['controller_birth']) > 1):
        raise ValueError('Stopped queue owner identity does not match release proof')
    if state['status'] not in (
            'infrastructure_stopped', 'infrastructure_stopped_repeated_opening_exit',
            'resource_stopped', 'stopped_at_boundary'):
        raise ValueError('Release does not refer to a stopped queue')
    try:
        owner = psutil.Process(proof['controller_pid'])
        if abs(owner.create_time() - proof['controller_birth']) < 0.01:
            raise ValueError('Stopped-batch controller is still alive')
    except psutil.NoSuchProcess:
        pass
    receipt = json.loads(Path(proof['terminal_receipt']).read_text())
    if Path(proof['terminal_receipt']).resolve().parent.parent != Path(proof['batch_directory']).resolve():
        raise ValueError('Terminal receipt is outside the stopped batch')
    native = receipt.get('native')
    if native is None:
        resource_path = Path(proof['resource_stop_receipt'])
        if (resource_path.parent != Path(proof['terminal_receipt']).parent
                or resource_path.name != 'native-resource-stop.json'
                or digest(resource_path) != proof['resource_stop_receipt_sha256']):
            raise ValueError('Resource-stop receipt is not bound to the stopped attempt')
        counters = json.loads(resource_path.read_text())['job_counters_after_cleanup']
    else:
        counters = native['job_counters']
    if counters['active_processes'] != 0:
        raise ValueError('Stopped native job has remaining owned processes')
    with gzip.open(proof['queue'], 'rt', encoding='utf-8') as stream:
        rows = list(map(json.loads, stream))
    if state['status'] == 'stopped_at_boundary':
        attempted = [row for row in rows if row['queue_index'] < state['next_queue_index']]
        if not attempted:
            raise ValueError('No terminal attempt exists before the stopped boundary')
        last_attempted = attempted[-1]['queue_index']
    else:
        last_attempted = state['last_queue_index']
    if receipt['queue_index'] != last_attempted:
        raise ValueError('Terminal receipt does not match stopped queue position')
    expected = [row for row in rows if row['queue_index'] > last_attempted]
    if proof['released_rows'] != expected or not expected:
        raise ValueError('Release is not exactly the unattempted queue suffix')
    for row in expected:
        case = Path(proof['batch_directory']) / f"case-{row['queue_index']:06d}"
        if case.exists():
            raise ValueError('A released assignment already has an attempt directory')
    return str(Path(proof['queue']).resolve()), {row['queue_index'] for row in expected}
