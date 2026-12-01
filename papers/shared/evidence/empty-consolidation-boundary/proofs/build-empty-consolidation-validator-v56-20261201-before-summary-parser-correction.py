"""Test and freeze the original-font-usage producer without replacing active runtimes."""
from pathlib import Path
import hashlib,importlib.util,json,os,re,shutil,time
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('bounded',BASE/'run-pfas-resave-before-shrink-20261201.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from native_job_receipts import OwnedJobExitTimeout
REPO=Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
ROOT=Path('G:/deltasieve-work/post-icde2027/empty-consolidation-v56-build-20261201')
RUNTIME=Path('D:/DSV2/runtime-empty-consolidation-v56-20261201')
assert not ROOT.exists() and not RUNTIME.exists();ROOT.mkdir();(ROOT/'temp').mkdir()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot():
    paths={REPO/'Cargo.toml',REPO/'Cargo.lock'}
    for directory in ['excel-shrink-core','excel-shrink-cli','apps/sheetshrink','crates/deltasieve-engine','crates/corpus-runner','crates/excel-automation','crates/preparation-web']:
        folder=REPO/directory;paths.add(folder/'Cargo.toml')
        for child in ['src','office-capture','assets','profiles']:
            if (folder/child).exists():paths.update(p for p in (folder/child).rglob('*') if p.is_file())
    paths.update((REPO/'profiles/corpora').glob('*.json'))
    return {str(p.relative_to(REPO)):digest(p) for p in sorted(paths)}
source_hashes=snapshot();started=time.time();tests=[]
commands=[('targeted-tests',['cargo','test','-p','excel-shrink-cli','--lib','--jobs','2','regression::targeted_comparison','--quiet']),('report-tests',['cargo','test','-p','excel-shrink-cli','--lib','--jobs','2','validation_report::tests','--quiet']),('validator-build',['cargo','build','--release','-p','excel-shrink-cli','--bin','deltasieve','--jobs','2'])]
for name,command in commands:
    m.native.require_resources()
    log_path=ROOT/(name+'.log');begin=time.time()
    with log_path.open('wb') as log:
        with m.native.MemoryJob(m.native.HELPERS,12*1024**3) as job:
            p=job.spawn(command,cwd=str(REPO),env=dict(os.environ,TEMP=str(ROOT/'temp'),TMP=str(ROOT/'temp')),stdout=log,stderr=log)
            m.psutil.Process(p.pid).nice(m.psutil.BELOW_NORMAL_PRIORITY_CLASS)
            while p.poll() is None:
                m.native.require_resources()
                if job.memory_events() or time.time()-begin>900:
                    job.terminate();raise RuntimeError('Test/build resource or time budget reached')
                time.sleep(2)
            try:
                counters=m.native.wait_for_owned_job_exit(job, timeout_seconds=10)
                cleanup={'forced':False}
            except OwnedJobExitTimeout:
                residual=[]
                for pid in job.process_ids():
                    try:
                        child=m.psutil.Process(pid)
                        residual.append({'pid':pid,'birth':child.create_time(),'name':child.name(),'command':child.cmdline()})
                    except m.psutil.NoSuchProcess:
                        residual.append({'pid':pid,'exited_during_inspection':True})
                cleanup={'forced':True,'exact_job_residual_processes':residual,'counters_before_termination':job.counters()}
                (ROOT/(name+'-residual-job.json')).write_text(json.dumps(cleanup,indent=2))
                job.terminate()
                counters=m.native.wait_for_owned_job_exit(job, timeout_seconds=10)
    record={'command':command,'returncode':p.returncode,'seconds':time.time()-begin,'job_counters':counters,'build_job_cleanup':cleanup,'log_sha256':digest(log_path)}
    if 'tests' in name:
        match=re.search(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored',log_path.read_text(errors='replace'))
        assert p.returncode==0 and match and int(match[1])>0,log_path
        record.update(passed=int(match[1]),failed=int(match[2]),ignored=int(match[3]))
    else:assert p.returncode==0,log_path
    tests.append(record)
    (ROOT/'progress.json').write_text(json.dumps({'completed':tests},indent=2));print(json.dumps({'phase':name,**record}),flush=True)
assert source_hashes==snapshot(),'Build inputs changed during tests or compilation'
shutil.copytree('D:/DSV2/runtime-single-visible-window-v52-20261201',RUNTIME)
shutil.copyfile(REPO/'target/release/deltasieve.exe',RUNTIME/'deltasieve.exe')
manifest={'started':started,'finished':time.time(),'runtime':str(RUNTIME),'binary_sha256':digest(RUNTIME/'deltasieve.exe'),'source_hashes':source_hashes,'tests_and_build':tests,'capture_policy':'targeted-content-grid-v56','admission_status':'isolated_empty_consolidation_native_qualification_pending','scope':'Only attribute-free empty standard-namespace dataConsolidate marker qualifies background extent; rebuild blockers retained. Native assets copied unchanged from v52. No corpus outputs or active runtimes replaced.'}
(BASE/'runtime-empty-consolidation-v56-20261201.json').write_text(json.dumps(manifest,indent=2));print(json.dumps({'runtime':str(RUNTIME),'binary_sha256':manifest['binary_sha256']}),flush=True)
