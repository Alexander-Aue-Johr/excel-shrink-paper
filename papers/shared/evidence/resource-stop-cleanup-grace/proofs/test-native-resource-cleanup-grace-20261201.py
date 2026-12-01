"""Exercise the production resource-stop handler with real kernel allocation failures."""
import ast
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
ROOT = Path('G:/deltasieve-work/post-icde2027/native-resource-cleanup-grace-20261201')
sys.path[:0] = [str(BASE),
               'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages',
               'G:/deltasieve-work/bounded-open-save-gotham-20261111/scripts']
import psutil
from memory_job import MemoryJob
from native_job_receipts import OwnedJobExitTimeout, wait_for_owned_job_exit
from run_bounded import available_commit_bytes

assert not ROOT.exists()
ROOT.mkdir()
template = BASE / 'native-production-template-20261201.py'
source = template.read_text()
tree = ast.parse(source)
function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                and node.name == 'finish_resource_stop')
namespace = dict(json=json, psutil=psutil, time=time,
                 available_commit_bytes=available_commit_bytes,
                 resources_available=lambda: min(psutil.virtual_memory().available,
                                                  available_commit_bytes()) >= 8 * 1024**3,
                 wait_for_owned_job_exit=wait_for_owned_job_exit,
                 OwnedJobExitTimeout=OwnedJobExitTimeout)
exec(compile(ast.Module(body=[function], type_ignores=[]), str(template), 'exec'), namespace)
handler = namespace['finish_resource_stop']
allocator = ROOT / 'allocator.py'
allocator.write_text('import sys\ntry:\n    data = bytearray(1024**3)\nexcept MemoryError:\n    sys.exit(7)\nsys.exit(0)\n')
wrapper = ROOT / 'wrapper.py'
wrapper.write_text('''import subprocess, sys, time
from pathlib import Path
result = subprocess.run([sys.executable, sys.argv[1]])
assert result.returncode == 7
if sys.argv[2] == "clean":
    time.sleep(3)
    Path(sys.argv[3]).write_text("cleanup completed")
else:
    while True:
        time.sleep(1)
sys.exit(7)
''')
records = []
helpers = Path('G:/deltasieve-work/bounded-open-save-gotham-20261111/software/helpers')
for name in ('clean', 'hung'):
    directory = ROOT / name
    directory.mkdir()
    marker = directory / 'cleanup-completed.txt'
    with (directory / 'child.log').open('wb') as log:
        with MemoryJob(helpers, 256 * 1024**2) as job:
            process = job.spawn([sys.executable, str(wrapper), str(allocator), name, str(marker)],
                                cwd=str(ROOT), env=dict(os.environ), stdout=log, stderr=log)
            deadline = time.monotonic() + 30
            while True:
                events = job.memory_events()
                if events:
                    break
                assert process.poll() is None, 'Wrapper exited before the allocation-limit notification'
                assert time.monotonic() < deadline, 'Allocation-limit notification missing'
                time.sleep(0.05)
            handler(job, process, directory, 'native', events, True)
            proof = json.loads((directory / 'native-resource-stop.json').read_text())
            assert proof['job_counters_after_cleanup']['active_processes'] == 0
            assert proof['forced_job_termination'] == (name == 'hung')
            assert marker.exists() == (name == 'clean')
            assert proof['launcher_exited_during_grace'] == (name == 'clean')
            records.append({'name': name, 'proof': proof})
output = BASE / 'native-resource-cleanup-grace-20261201-proof.json'
assert not output.exists()
output.write_text(json.dumps({
    'verified': time.time(),
    'template_sha256': hashlib.sha256(template.read_bytes()).hexdigest(),
    'status': 'real_kernel_allocation_failure_grace_and_bounded_fallback_verified',
    'records': records,
    'limitations': ['Native Excel resource-exhaustion recovery still needs an end-to-end control; these controls exercise real contained Python launchers and kernel job limits.'],
}, indent=2))
print(str(output), flush=True)
