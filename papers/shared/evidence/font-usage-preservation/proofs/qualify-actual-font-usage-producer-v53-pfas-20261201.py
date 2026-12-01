"""Exercise the actual isolated font-usage producer, then compare its PFAS output."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,shutil,subprocess,sys,time
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('bounded',BASE/'run-pfas-resave-before-shrink-20261201.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
manifest_path=BASE/'runtime-original-font-usage-producer-v53-20261201.json'
# Wait for the identified build, not for a lock file or a guessed duration.
if not manifest_path.exists():
    owners=[]
    for p in m.psutil.process_iter(['pid','name','cmdline','create_time']):
        try:
            if p.info['name'].lower().startswith('python') and any(Path(a).name=='build-original-font-usage-producer-v53-20261201.py' for a in p.info['cmdline'] or []):owners.append(p)
        except (m.psutil.NoSuchProcess,m.psutil.AccessDenied):pass
    assert len(owners)==1,'Expected the one live isolated producer build'
    owner=owners[0];birth=owner.create_time()
    while not manifest_path.exists():
        try:
            current=m.psutil.Process(owner.pid)
            assert abs(current.create_time()-birth)<.01,'Producer build owner identity changed'
            assert any(Path(a).name=='build-original-font-usage-producer-v53-20261201.py' for a in current.cmdline()),'Producer build command changed'
        except m.psutil.NoSuchProcess:raise RuntimeError('Producer build ended without a frozen manifest')
        time.sleep(5)
manifest=json.loads(manifest_path.read_text())
assert manifest['admission_status']=='isolated_actual_producer_and_native_qualification_pending'
binary=Path(manifest['runtime'])/'sheetshrink.exe'
assert m.native.digest(binary)==manifest['binary_sha256']
m.ROOT=Path('G:/deltasieve-work/post-icde2027/pfas-actual-font-usage-producer-v53-20261201')
assert not m.ROOT.exists();m.ROOT.mkdir();(m.ROOT/'temp').mkdir();(m.ROOT/'input').mkdir()
name='PFAS Universe Supplemental A Data_final_e0b539a99ca4.xlsx'
source=Path('G:/deltasieve-work/post-icde2027/pfas-font-normalization-controls-20261201/inputs/00-original.xlsx')
assert m.native.digest(source)=='e0b539a99ca4cf11130f8ff62cf91016aad62fa962ea28d3236a74f543df5cac'
frozen=m.ROOT/'input'/name;shutil.copyfile(source,frozen);assert m.native.digest(frozen)==m.native.digest(source)
command=[str(binary),'shrink',str(m.ROOT/'input'),str(m.ROOT/'optimized'),'--rayon-threads','16','--writer-workers','2','--max-active-workbooks','1','--parallel-range-chunk-size','16777216','--largest-first','--batch-report',str(m.ROOT/'batch-report.json'),'--trace-file',str(m.ROOT/'producer-trace.json')]
m.run_bounded(command,m.ROOT/'producer.log')
report=json.loads((m.ROOT/'batch-report.json').read_text());assert report['summary']['failed']==0 and report['summary']['skipped']==0
candidate=m.ROOT/'optimized'/name;assert candidate.is_file()
assert m.native.digest(frozen)==m.native.digest(source)
record={'status':'actual_producer_completed_native_pending','producer_binary_sha256':manifest['binary_sha256'],'producer_manifest_sha256':m.native.digest(manifest_path),'source_sha256':m.native.digest(source),'candidate_sha256':m.native.digest(candidate),'candidate':str(candidate),'report_summary':report['summary'],'scope':'Actual new producer output in isolated directory, not yet admitted into the corpus inventory.'}
(m.ROOT/'result.json').write_text(json.dumps(record,indent=2));print(json.dumps(record),flush=True)
# The production validator stays unchanged and uses its already qualified assets.
source_run='pfas-restored-font-anchor-native-control-20261201';native_name='pfas-actual-font-usage-v53-native-20261201'
row={'queue_index':998553,'corpus':'datagov','name':name,'original':str(source),'sheetshrink':str(candidate),'original_sha256':record['source_sha256'],'sheetshrink_sha256':record['candidate_sha256'],'workbook_reduction_percent':100*(1-candidate.stat().st_size/source.stat().st_size),'maximum_worksheet_reduction_percent':None,'worksheet_declaration_issues':[],'diagnostic_scope':'Actual new producer qualification; current corpus inventory still pins the earlier output.'}
queue=BASE/(native_name+'-queue.jsonl.gz');assert not queue.exists()
with gzip.open(queue,'wt') as f:f.write(json.dumps(row)+'\n')
summary=json.loads((BASE/(source_run+'-summary.json')).read_text());summary.update(queue_sha256=m.native.digest(queue),scope=row['diagnostic_scope'])
(BASE/(native_name+'-summary.json')).write_text(json.dumps(summary,indent=2))
s=(BASE/('run-'+source_run+'.py')).read_text().replace(source_run,native_name)
script=BASE/('run-'+native_name+'.py');assert not script.exists();script.write_text(s)
subprocess.run([sys.executable,str(script)],check=True)
