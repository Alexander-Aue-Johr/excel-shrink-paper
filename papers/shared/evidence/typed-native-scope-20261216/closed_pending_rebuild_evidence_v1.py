"""Recognize a closed pending-rebuild failure, never a successful comparison."""
import json
from pathlib import Path

import psutil

from producer_revision_evidence import digest


def require(condition, message):
    if condition is not True:
        raise ValueError(message)


def verify_failure_facts(receipt, payload, metrics):
    require(receipt['returncode'] == 1, 'Unexpected native return code')
    require(receipt['job_counters']['active_processes'] == 0, 'Native job is not closed')
    require(payload['operation'] == 'targeted', 'Unexpected operation')
    require(payload['diagnostic_error'] == {'code': 'DIAGNOSIS_FAILED', 'message': 'Targeted rebuild did not finish'}, 'Unrecognized diagnostic failure')
    require(payload['uploaded_images'] == 0 and payload['checksum_tiles'] == 0, 'Capture activity requires investigation')
    progress = payload['pane_resources']['targeted_progress']
    require(progress['stage'] == 'rebuild_waiting_for_calculation', 'Failure was not in rebuild wait')
    require(progress['calculation']['calculation_state'] == 'Pending', 'Calculation was not pending')
    require(progress['calculation']['observation_count'] > 0, 'Missing calculation observations')
    require(bool(metrics), 'Missing resident closure evidence')
    for session in metrics:
        require(session['profile_job_exit_confirmed'] is True, 'Profile exit is unconfirmed')
        require(session['status'] in {'cancelled', 'closed', 'completed'}, 'Unexpected resident state')
        require(bool(session['clients']), 'Missing owned clients')
        for client in session['clients'].values():
            require(client['status'] == 'closed' and client['closed'] is True and client['process_alive'] is False, 'Owned client is not closed')
    return dict(disposition='supported_pending_rebuild_timeout', coverage_credit=False,
                scope='Closed data-specific failure, not a visual result. Resume unrelated cases only after independent runtime, health, profile and registration guards pass.')


def inspect_closed_pending_rebuild(root):
    root = Path(root)
    receipt_path = root / 'native-control.receipt.json'
    failure_path = root / 'comparison/failure.json'
    receipt = json.loads(receipt_path.read_bytes())
    failure = json.loads(failure_path.read_bytes())
    prefix = 'Excel host: '
    require(failure['error'].startswith(prefix), 'Unexpected failure envelope')
    encoded, _ = json.JSONDecoder().raw_decode(failure['error'][len(prefix):])
    require(isinstance(encoded, str), 'Unexpected host response type')
    payload, _ = json.JSONDecoder().raw_decode(encoded)
    paths = list((root / 'comparison').glob('**/metrics.json'))
    metrics = [json.loads(p.read_bytes()) for p in paths]
    result = verify_failure_facts(receipt, payload, metrics)
    for session in metrics:
        for client in session['clients'].values():
            try:
                process = psutil.Process(client['pid'])
                require(abs(process.create_time() * 1000 - client['process_started_unix_ms']) > 10, 'Owned process still exists')
            except psutil.NoSuchProcess:
                pass
    result['bindings'] = {str(p): digest(p) for p in [receipt_path, failure_path, *paths]}
    result['root'] = str(root)
    return result
