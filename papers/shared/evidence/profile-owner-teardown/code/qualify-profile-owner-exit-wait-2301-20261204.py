"""Qualify bounded profile teardown waits with unit mutations and real owned processes."""
import ctypes
from ctypes import wintypes
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time

BASE=Path(__file__).parent
ROOT=Path('I:/deltasieve-work/post-icde2027/profile-owner-exit-wait-controls-2301-20261204')
REPO=Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
sys.path[:0]=['G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages',
              'G:/deltasieve-work/bounded-open-save-gotham-20261111/scripts']
import psutil
from memory_job import MemoryJob
from native_job_receipts import wait_for_owned_job_exit
import native_resource_profile_recovery_v2 as recovery


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    proof_path=BASE/'profile-owner-exit-wait-controls-2301-20261204.json'
    assert not proof_path.exists() and not ROOT.exists()
    ROOT.mkdir()
    source=REPO/'tools/distributed/native_resource_profile_recovery_v2.py'
    tests=REPO/'tools/distributed/tests/test_native_resource_profile_recovery_v2.py'
    assert digest(source)==digest(BASE/source.name)
    with (ROOT/'unit-tests.log').open('xb') as log:
        result=subprocess.run([sys.executable,'-X','utf8',str(tests),'-v'],stdout=log,stderr=log)
    assert result.returncode==0
    controls=[]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    with (ROOT/'owned-processes.log').open('xb') as log:
        for label,seconds in [('delayed_exit',0.4),('live_owner_timeout',30.0)]:
            with MemoryJob(Path('G:/deltasieve-work/bounded-open-save-gotham-20261111/software/helpers'),128*2**20) as job:
                process=job.spawn([sys.executable,'-c','import time; time.sleep('+str(seconds)+')'],
                                  cwd=str(ROOT),stdout=log,stderr=log)
                birth=recovery.live_process_birth_ms(process.pid)
                assert birth is not None
                assert abs(psutil.Process(process.pid).create_time()*1000-birth)<1.01
                held=kernel.OpenProcess(0x1000|0x100000,False,process.pid)
                assert held
                started=time.monotonic()
                try:
                    if label=='delayed_exit':
                        recovery.wait_for_owner_exit(process.pid,birth)
                        elapsed=time.monotonic()-started
                        assert recovery.live_process_birth_ms(process.pid) is None
                        process.wait(timeout=5)
                        assert process.returncode==0
                        counters=wait_for_owned_job_exit(job)
                        controls.append(dict(label=label,pid=process.pid,owner_started_ms=birth,
                            elapsed=elapsed,held_handle_exit_recognized=True,job_counters=counters))
                    else:
                        # A wrong creation identity must not wait for or affect
                        # this unrelated live process. No certificate is made.
                        wrong_started=time.monotonic()
                        recovery.wait_for_owner_exit(process.pid,birth-1)
                        wrong_elapsed=time.monotonic()-wrong_started
                        assert recovery.live_process_birth_ms(process.pid)==birth
                        try:
                            recovery.wait_for_owner_exit(process.pid,birth)
                        except ValueError as error:
                            assert 'remains alive after bounded exit wait' in str(error)
                        else:
                            raise AssertionError('Genuine live owner was certified exited')
                        elapsed=time.monotonic()-started
                        assert recovery.live_process_birth_ms(process.pid)==birth
                        job.terminate()
                        counters=wait_for_owned_job_exit(job)
                        owner_after_drain=recovery.live_process_birth_ms(process.pid)
                        teardown_started=time.monotonic()
                        recovery.wait_for_owner_exit(process.pid,birth)
                        teardown_elapsed=time.monotonic()-teardown_started
                        assert recovery.live_process_birth_ms(process.pid) is None
                        controls.append(dict(label=label,pid=process.pid,owner_started_ms=birth,
                            elapsed=elapsed,wrong_birth_elapsed=wrong_elapsed,
                            post_drain_owner_was_still_live=owner_after_drain==birth,
                            post_drain_exit_wait_elapsed=teardown_elapsed,
                            live_owner_refused=True,held_handle_exit_recognized=True,job_counters=counters))
                finally:
                    kernel.CloseHandle(held)
    proof=dict(status='bounded_owner_exit_wait_qualified_with_owned_process_controls',
        helper_sha256=digest(source),tests_sha256=digest(tests),unit_tests_returncode=result.returncode,
        unit_test_cases=12,unit_log_sha256=digest(ROOT/'unit-tests.log'),controls=controls,
        owner_timeout_seconds=recovery.OWNER_EXIT_TIMEOUT_SECONDS,
        polling_seconds=recovery.OWNER_EXIT_POLL_SECONDS,
        native_comparisons=0,researcher_reviewed=False,
        scope='Synthetic publisher fixtures plus two real owned Python processes test lifecycle only. No extra Excel session, native comparison, corpus credit or production rollout is implied. Old helper remains unchanged.')
    proof_path.write_text(json.dumps(proof,indent=2),encoding='utf-8');print(json.dumps(proof))


if __name__=='__main__':main()
