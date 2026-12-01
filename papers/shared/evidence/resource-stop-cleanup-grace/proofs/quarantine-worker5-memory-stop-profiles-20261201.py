"""Cold-quarantine only the verified-dead failed worker's profiles and restore its registrations."""
import gzip
import hashlib
import json
import msvcrt
import os
import sys
import time
import winreg
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027').resolve()
sys.path.insert(0, 'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages')
import psutil

NAME = 'production-v58-worker5-batch0005-next200-20261201'
attempt = WORK / NAME / 'case-007238/comparison'
pool = WORK / 'production-v45-worker5-20261201/profiles'
destination = WORK / 'quarantine-worker5-memory-stop-profiles-20261201'
assert pool.resolve().is_relative_to(WORK) and destination.resolve().is_relative_to(WORK)
assert not destination.exists()
state = json.loads((BASE / (NAME + '-state.json')).read_text())
assert state['status'] == 'resource_stopped' and state['last_queue_index'] == 7238
identities = {}


def remember(pid, birth):
    identities[int(pid)] = float(birth)


markers = []
for path in pool.glob('slot-*/in-use'):
    marker = json.loads(path.read_text())
    assert Path(marker['session']).resolve().is_relative_to(attempt.resolve())
    remember(marker['owner_pid'], marker['owner_started_ms'] / 1000)
    markers.append({'path': str(path), 'value': marker})
assert len(markers) == 2
for path in attempt.glob('resident-*/session/metrics.json'):
    metrics = json.loads(path.read_text(encoding='utf-8-sig'))
    for process in metrics['owned_process_resources']:
        remember(process['pid'], process['process_started_unix_ms'] / 1000)
with gzip.open(BASE / 'all-native-resource-observation-004-20261201.jsonl.gz', 'rt') as stream:
    try:
        for line in stream:
            observation = json.loads(line)
            if not 1796147038 <= observation.get('observed', 0) <= 1796147492:
                continue
            for process in observation.get('owned_process_resources', []):
                if process['lane'] == NAME:
                    remember(process['pid'], process['birth'])
    except EOFError:
        pass  # The independently live observer can still be appending its last gzip member.
for pid, birth in identities.items():
    try:
        assert abs(psutil.Process(pid).create_time() - birth) > 0.02, 'Recorded owner remains live'
    except psutil.NoSuchProcess:
        pass
needles = [str(pool).lower(), str(WORK / NAME).lower()]
for process in psutil.process_iter(['name', 'cmdline']):
    if (process.info['name'] or '').lower() not in ('excel.exe', 'msedgewebview2.exe', 'deltasieve.exe'):
        continue
    for argument in process.info['cmdline'] or []:
        normalized = argument.replace('/', '\\').lower()
        assert not any(needle in normalized for needle in needles), 'A live native process references the old pool or attempt'
for slot in pool.glob('slot-*'):
    with (slot / 'lease.lock').open('r+b') as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)

registry_path = r'Software\Microsoft\Office\16.0\WEF\Developer'
key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE)
registrations = []
for path in attempt.glob('resident-*/session/addin-registration-*.json'):
    journal = json.loads(path.read_text(encoding='utf-8-sig'))
    assert journal['previous_exists'] is False
    assert Path(journal['manifest']).resolve().is_relative_to((WORK / NAME).resolve())
    try:
        current, kind = winreg.QueryValueEx(key, journal['id'])
    except FileNotFoundError:
        current, kind = None, None
    assert current in (None, journal['manifest']), 'Registration changed since this attempt'
    registrations.append({'journal': str(path), 'id': journal['id'], 'value': current, 'kind': kind})
assert len(registrations) == 2
backup = BASE / 'worker5-memory-stop-registration-backup-20261201.json'
assert not backup.exists()
with backup.open('x') as stream:
    json.dump({'created': time.time(), 'registry_path': registry_path, 'values': registrations}, stream, indent=2)
    stream.flush()
    os.fsync(stream.fileno())
for record in registrations:
    if record['value'] is not None:
        assert winreg.QueryValueEx(key, record['id']) == (record['value'], record['kind'])
        winreg.DeleteValue(key, record['id'])
    try:
        winreg.QueryValueEx(key, record['id'])
    except FileNotFoundError:
        continue
    raise RuntimeError('Registration readback did not confirm the prior absent state')
key.Close()
pool.rename(destination)
proof = {
    'verified': time.time(),
    'status': 'dead_worker_profiles_cold_quarantined_and_exact_registrations_restored',
    'old_pool': str(pool), 'quarantine': str(destination), 'markers_preserved': markers,
    'recorded_pid_births_rechecked_gone': identities,
    'registry_backup': str(backup),
    'registry_backup_sha256': hashlib.sha256(backup.read_bytes()).hexdigest(),
    'limitations': ['No missing historical whole-job exit certificate was invented. This is cold quarantine, not warm profile recovery.'],
}
output = BASE / 'worker5-memory-stop-profile-quarantine-20261201-proof.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
print(json.dumps({'proof': str(output), 'owned_identities_gone': len(identities)}), flush=True)
