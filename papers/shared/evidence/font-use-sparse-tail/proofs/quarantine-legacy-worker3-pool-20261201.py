"""Preserve unconfirmed legacy profiles without pretending their leases were released."""
from pathlib import Path
import hashlib
import json
import msvcrt
import os
import sys
import time

sys.path.insert(0, 'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages')
import psutil

WORK = Path('G:/deltasieve-work/post-icde2027').resolve()
BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
pool = WORK / 'production-v43-worker3-20261201/profiles'
destination = WORK / 'quarantine-legacy-worker3-profiles-20261201'
assert pool.resolve().is_relative_to(WORK) and destination.resolve().is_relative_to(WORK)
assert pool.is_dir() and not pool.is_symlink() and not pool.is_junction()
assert not destination.exists()
state = json.loads((BASE / 'production-v56-worker3-next96-20261201-state.json').read_text())
assert state['status'] == 'resource_stopped'
snapshot = json.loads((BASE / 'pfas-v45-supersession-request-20261201.json').read_text())
for identity in snapshot['exact_owned_processes_before']:
    try:
        process = psutil.Process(identity['pid'])
        assert abs(process.create_time() - identity['birth']) >= .01
    except psutil.NoSuchProcess:
        pass
markers = []
locks = []
try:
    for slot in sorted(pool.glob('slot-*')):
        assert slot.is_dir() and not slot.is_symlink() and not slot.is_junction()
        marker_path = slot / 'in-use'
        raw = marker_path.read_bytes()
        marker = json.loads(raw)
        assert marker['owner_pid'] in [30548, 32352]
        try:
            owner = psutil.Process(marker['owner_pid'])
            assert abs(owner.create_time() * 1000 - marker['owner_started_ms']) >= 10
        except psutil.NoSuchProcess:
            pass
        handle = os.open(slot / 'lease.lock', os.O_RDWR | os.O_BINARY)
        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
        locks.append(handle)
        markers.append({'slot': slot.name, 'marker': marker, 'marker_sha256': hashlib.sha256(raw).hexdigest()})
    assert len(markers) == 4
    # No currently running browser may retain the original user-data-folder path.
    for process in psutil.process_iter(['name']):
        try:
            if process.info['name'].lower() == 'msedgewebview2.exe':
                assert not any(str(pool).lower() in arg.lower() for arg in process.cmdline())
        except psutil.NoSuchProcess:
            pass
finally:
    for handle in locks:
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
        os.close(handle)
# Both launch queues are terminal and no other worker uses this dedicated pool.
assert all(hashlib.sha256((pool / item['slot'] / 'in-use').read_bytes()).hexdigest() == item['marker_sha256'] for item in markers)
pool.rename(destination)
pool.mkdir()
proof = {'observed': time.time(), 'source_pool': str(pool), 'quarantine': str(destination),
         'markers_preserved': markers, 'old_snapshot_processes_exited': True,
         'no_live_matching_webview_command': True, 'new_active_pool_slots': 0,
         'scope': 'One-time legacy quarantine, not successful warm reuse and not an invented whole-job-exit receipt. Old caches and markers preserved; active pool remains capped at two by its launcher guard. Forced-launcher-abort recovery still needs correction and fault testing.'}
(BASE / 'worker3-legacy-profile-quarantine-proof-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof), flush=True)
