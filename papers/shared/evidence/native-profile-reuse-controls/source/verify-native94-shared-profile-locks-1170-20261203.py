"""Observe two live native owners and test their four existing Windows locks."""
import collections
import ctypes
from ctypes import wintypes
import hashlib
import json
import msvcrt
import time
from pathlib import Path

import psutil

BASE = Path(__file__).parent
POOL = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')
BINARY = Path('D:/DSV2/runtime-png-partition-v94-20261203/deltasieve.exe')
RUNNERS = {40212: 1796306995.8694785, 54268: 1796308858.6504476}


class Overlapped(ctypes.Structure):
    _fields_ = [
        ('internal', ctypes.c_size_t), ('internal_high', ctypes.c_size_t),
        ('offset', wintypes.DWORD), ('offset_high', wintypes.DWORD), ('event', wintypes.HANDLE),
    ]


kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.LockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                             wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(Overlapped)]
kernel.LockFileEx.restype = wintypes.BOOL
kernel.UnlockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                               wintypes.DWORD, ctypes.POINTER(Overlapped)]
kernel.UnlockFileEx.restype = wintypes.BOOL


def lock_is_held(path):
    """Never wait or modify content; immediately release an unexpectedly free lock."""
    with path.open('r+b', buffering=0) as stream:
        handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
        overlap = Overlapped()
        if kernel.LockFileEx(handle, 3, 0, 1, 0, ctypes.byref(overlap)):
            assert kernel.UnlockFileEx(handle, 0, 1, 0, ctypes.byref(overlap))
            return False
        error = ctypes.get_last_error()
        if error != 33:  # ERROR_LOCK_VIOLATION, not a generic access failure.
            raise ctypes.WinError(error)
        return True


def observe():
    slots = sorted(POOL.glob('slot-*'))
    assert len(slots) == 4
    raw = [(slot / 'in-use').read_bytes() for slot in slots]
    markers = [json.loads(value) for value in raw]
    owners = collections.Counter(marker['owner_pid'] for marker in markers)
    if len(owners) != 2 or set(owners.values()) != {2}:
        return None
    runner_children = {}
    for pid, birth in RUNNERS.items():
        runner = psutil.Process(pid)
        assert abs(runner.create_time() - birth) < .001
        runner_children[pid] = {child.pid for child in runner.children(recursive=True)}
    observations = []
    used_runners = set()
    for pid in owners:
        owner = psutil.Process(pid)
        birth = owner.create_time()
        assert owner.exe().lower() == str(BINARY).lower()
        command = owner.cmdline()
        assert 'targeted-compare' in command
        output = Path(command[command.index('--output') + 1])
        assert output.resolve().is_relative_to(Path('D:/DSV2/recovered-native-20261203').resolve())
        matching = [runner for runner, children in runner_children.items() if pid in children]
        assert len(matching) == 1
        used_runners.add(matching[0])
        selected = [(slot, marker) for slot, marker in zip(slots, markers) if marker['owner_pid'] == pid]
        for slot, marker in selected:
            assert abs(marker['owner_started_ms'] - birth * 1000) < 20
            assert Path(marker['session']).parent.parent == output
            if not lock_is_held(slot / 'lease.lock'):
                return None
        observations.append(dict(pid=pid, birth=birth, runner_pid=matching[0], output=str(output),
                                 slots=[slot.name for slot, _ in selected]))
    if len(used_runners) != 2:
        return None
    if [(slot / 'in-use').read_bytes() for slot in slots] != raw:
        return None
    for owner in observations:
        assert psutil.Process(owner['pid']).create_time() == owner['birth']
    return dict(owners=observations, markers=markers,
                marker_sha256=[hashlib.sha256(value).hexdigest() for value in raw])


def main():
    negative = Path('D:/DSV2/profile-lock-negative-control-1170-20261203.bin')
    with negative.open('xb'):
        pass
    assert lock_is_held(negative) is False
    deadline = time.monotonic() + 60
    while True:
        try:
            observation = observe()
        except (FileNotFoundError, PermissionError, json.JSONDecodeError, psutil.NoSuchProcess):
            observation = None
        if observation:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError('No coherent four-lease live epoch observed; no concurrency proof issued')
        time.sleep(.1)
    proof = dict(at=time.time(), status='two_native_processes_four_distinct_locked_profiles_observed',
                 pool=str(POOL), profile_slots=4, lock_violation_error=33,
                 free_lock_negative_control_passed=True, **observation,
                 scope='One coherent live epoch of two actual production Rust owners in the same four-slot pool. Windows rejected all four nonblocking lock probes. Marker bytes and owner birth times stayed unchanged. Not a48hclaim or proof about all future schedules.')
    output = BASE / 'native94-shared-profile-lock-proof-1170-20261203.json'
    with output.open('x') as stream:
        json.dump(proof, stream, indent=2)
    print(json.dumps(dict(status=proof['status'], owners=len(proof['owners']), profile_slots=4)))


if __name__ == '__main__':
    main()
