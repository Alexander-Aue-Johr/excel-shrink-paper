"""Wait for the exact contained job, rather than only its launcher process."""
import time


class OwnedJobExitTimeout(RuntimeError):
    pass


def wait_for_owned_job_exit(job, timeout_seconds=10):
    deadline = time.monotonic() + timeout_seconds
    while True:
        counters = job.counters()
        if counters['active_processes'] == 0:
            return counters
        if time.monotonic() >= deadline:
            raise OwnedJobExitTimeout('Owned job processes did not exit after the launcher completed')
        time.sleep(0.05)
