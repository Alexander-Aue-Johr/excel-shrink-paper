"""Positive real failure and rejection controls for bounded batch continuation."""
from copy import deepcopy
import json
from pathlib import Path
import time

from closed_pending_rebuild_evidence_v1 import inspect_closed_pending_rebuild, verify_failure_facts
from producer_revision_evidence import digest

BASE = Path(__file__).parent
ROOT = Path('G:/deltasieve-work/post-icde2027/h574007-ceac9e8b51721c9607165fe12f6d40f95bcaf36dfded0eca8b3dfae818cb5997')
OUTPUT = BASE / 'closed-pending-rebuild-controls-20261216-4118.json'
assert not OUTPUT.exists()
positive = inspect_closed_pending_rebuild(ROOT)
receipt = json.loads((ROOT / 'native-control.receipt.json').read_bytes())
error = json.loads((ROOT / 'comparison/failure.json').read_bytes())['error']
encoded, _ = json.JSONDecoder().raw_decode(error[len('Excel host: '):])
payload, _ = json.JSONDecoder().raw_decode(encoded)
metrics = [json.loads(p.read_bytes()) for p in (ROOT / 'comparison').glob('**/metrics.json')]
controls = []
mutations = [
    ('active_job', lambda r, p, m: r['job_counters'].update(active_processes=1)),
    ('return_code', lambda r, p, m: r.update(returncode=2)),
    ('capture_started', lambda r, p, m: p.update(uploaded_images=1)),
    ('checksum_started', lambda r, p, m: p.update(checksum_tiles=1)),
    ('unknown_error', lambda r, p, m: p['diagnostic_error'].update(code='UNKNOWN')),
    ('unknown_message', lambda r, p, m: p['diagnostic_error'].update(message='Other failure')),
    ('capture_stage', lambda r, p, m: p['pane_resources']['targeted_progress'].update(stage='capture')),
    ('calculating_state', lambda r, p, m: p['pane_resources']['targeted_progress']['calculation'].update(calculation_state='Calculating')),
    ('missing_observations', lambda r, p, m: p['pane_resources']['targeted_progress']['calculation'].update(observation_count=0)),
    ('profile_unconfirmed', lambda r, p, m: m[0].update(profile_job_exit_confirmed=False)),
    ('client_alive', lambda r, p, m: next(iter(m[0]['clients'].values())).update(process_alive=True)),
    ('client_unclosed', lambda r, p, m: next(iter(m[0]['clients'].values())).update(closed=False)),
    ('missing_metrics', lambda r, p, m: m.clear()),
]
for name, mutate in mutations:
    r, p, m = deepcopy(receipt), deepcopy(payload), deepcopy(metrics)
    mutate(r, p, m)
    try:
        verify_failure_facts(r, p, m)
    except ValueError:
        controls.append(dict(name=name, result='rejected'))
    else:
        raise AssertionError(name)
assert len(controls) == 13
OUTPUT.write_text(json.dumps(dict(at=time.time(), status='one_real_closed_failure_and13_rejections_passed', positive=positive, controls=controls,
                                 bindings={str(p): digest(p) for p in [Path(__file__), BASE / 'closed_pending_rebuild_evidence_v1.py']},
                                 scope='No native session or coverage credit. Only an observed Pending rebuild timeout with no capture and confirmed closed owned processes is recognized.'), indent=2), encoding='utf-8')
print('One real closed failure and13 rejection controls passed.')
