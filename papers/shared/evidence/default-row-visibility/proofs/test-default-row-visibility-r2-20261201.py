import hashlib,importlib.util,json,os,time
from pathlib import Path
b=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
from native_job_receipts import OwnedJobExitTimeout
spec=importlib.util.spec_from_file_location('bounded',b/'run-pfas-resave-before-shrink-20261201.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
root=Path('G:/deltasieve-work/post-icde2027/row-default-visibility-core-tests-r2-20261201');assert not root.exists();root.mkdir();(root/'temp').mkdir()
repo=Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
paths=[repo/'excel-shrink-core/src/sheet'/name for name in ['row_visibility.rs','mod.rs','output.rs','tail_fill_regression_tests.rs']]
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before={str(p):digest(p) for p in paths}
command=['cargo','test','-p','excel-shrink-core','--lib','--jobs','2','--quiet'];started=time.time()
with (root/'core-tests.log').open('wb') as log:
 with m.native.MemoryJob(m.native.HELPERS,12*1024**3) as job:
  p=job.spawn(command,cwd=str(repo),env=dict(os.environ,TEMP=str(root/'temp'),TMP=str(root/'temp')),stdout=log,stderr=log)
  m.psutil.Process(p.pid).nice(m.psutil.BELOW_NORMAL_PRIORITY_CLASS)
  while p.poll() is None:
   m.native.require_resources()
   if job.memory_events() or time.time()-started>900:job.terminate();raise RuntimeError('Core test resource budget')
   time.sleep(2)
  try:counters=m.native.wait_for_owned_job_exit(job,timeout_seconds=10);forced=False
  except OwnedJobExitTimeout:
   (root/'residual-job.json').write_text(json.dumps({'pids':job.process_ids(),'counters':job.counters()}));job.terminate();counters=m.native.wait_for_owned_job_exit(job);forced=True
assert before=={str(p):digest(p) for p in paths}
proof={'command':command,'returncode':p.returncode,'seconds':time.time()-started,'job_counters':counters,'forced_build_job_cleanup':forced,'source_hashes':before,'log_sha256':digest(root/'core-tests.log')}
(root/'receipt.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof));assert p.returncode==0
