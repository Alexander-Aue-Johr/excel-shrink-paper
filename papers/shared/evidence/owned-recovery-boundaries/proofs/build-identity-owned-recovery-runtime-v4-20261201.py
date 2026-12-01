"""Freeze an owned-recovery rebuild helper without replacing active runtimes."""
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path[:0] = [
    'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages',
    'G:/deltasieve-work/bounded-open-save-gotham-20261111/scripts',
]
import psutil
from memory_job import MemoryJob
from native_job_receipts import wait_for_owned_job_exit, OwnedJobExitTimeout
from run_bounded import available_commit_bytes

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
REPO = Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
RUNTIME = Path('D:/DSV2/runtime-identity-owned-recovery-v4-20261201')
assert not RUNTIME.exists()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_paths():
    paths = [REPO / 'Cargo.toml', REPO / 'Cargo.lock']
    for directory in ['apps/excel-rebuild', 'crates/excel-automation',
                      'crates/corpus-runner', 'crates/preparation-web']:
        root = REPO / directory
        paths.append(root / 'Cargo.toml')
        paths.extend(path for path in (root / 'src').rglob('*') if path.is_file())
    for directory in ['crates/excel-shrink-cli/office-capture', 'crates/excel-shrink-cli/src/regression']:
        paths.extend(path for path in (REPO / directory).rglob('*') if path.is_file())
    return sorted(set(paths))


proof_path = BASE / 'owned-recovery-shutdown-unit-proof-20261201.json'
proof = json.loads(proof_path.read_text())
assert proof['exit_code'] == 0 and proof['passed'] == 25
assert all(digest(REPO / path) == expected for path, expected in proof['source_hashes'].items())
paths = source_paths()
sources = {str(path.relative_to(REPO)): digest(path) for path in paths}
started = time.time()
helper_cleanup = []
with (BASE / 'identity-owned-recovery-v4-build-20261201.log').open('wb') as log:
    with MemoryJob(Path('G:/deltasieve-work/bounded-open-save-gotham-20261111/software/helpers'), 12 * 1024**3) as job:
        process = job.spawn(['cargo', 'build', '--release', '-p', 'excel-rebuild', '--jobs', '2'],
                            cwd=str(REPO), env=dict(os.environ), stdout=log, stderr=log)
        psutil.Process(process.pid).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        while process.poll() is None:
            if min(psutil.virtual_memory().available, available_commit_bytes()) < 8 * 1024**3 or job.memory_events():
                job.terminate()
                raise RuntimeError('Rebuild helper build reached its memory reserve')
            if any(shutil.disk_usage(d + ':/').free < n * 1024**3 for d, n in [('C', 3), ('V', 8), ('D', 16), ('G', 100), ('J', 16)]):
                job.terminate()
                raise RuntimeError('Rebuild helper build reached its disk reserve')
            time.sleep(2)
        assert process.returncode == 0, 'Inspect the build log'
        try:
            counters = wait_for_owned_job_exit(job)
        except OwnedJobExitTimeout:
            for pid in job.process_ids():
                try:
                    owner = psutil.Process(pid)
                    helper_cleanup.append({'pid': pid, 'birth': owner.create_time(), 'name': owner.name()})
                except psutil.NoSuchProcess:
                    pass
            job.terminate()
            counters = wait_for_owned_job_exit(job)
assert paths == source_paths()
assert sources == {str(path.relative_to(REPO)): digest(path) for path in paths}, 'Sources changed during build'
RUNTIME.mkdir()
shutil.copy2(REPO / 'target/release/excel-rebuild.exe', RUNTIME / 'excel-rebuild.exe')
manifest = {
    'runtime': str(RUNTIME), 'binary_sha256': digest(RUNTIME / 'excel-rebuild.exe'),
    'started': started, 'finished': time.time(), 'source_hashes': sources,
    'build_job_counters': counters, 'build_helper_cleanup': helper_cleanup,
    'unit_proof': str(proof_path), 'unit_proof_sha256': digest(proof_path),
    'scope': 'Original-only full-rebuild controls; closed-worker recovery cleanup follows exact process exit. No paired pixel-comparison claim.',
    'admission_status': 'isolated_native_qualification_pending',
}
(BASE / 'identity-owned-recovery-runtime-v4-20261201.json').write_text(json.dumps(manifest, indent=2))
print(json.dumps({key: manifest[key] for key in ['runtime', 'binary_sha256', 'admission_status']}), flush=True)
