"""Recheck the two confirmed producer regressions with the new font-usage producer."""
from pathlib import Path
import gzip,hashlib,importlib.util,json,shutil,subprocess,sys
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('bounded',BASE/'run-pfas-resave-before-shrink-20261201.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with gzip.open(BASE/'all-corpus-validation-inventory-20261201.jsonl.gz','rt') as f:inventory=[json.loads(line) for line in f]
selected=[]
for corpus,name in [('enron','f12f0da65c6ebc94d62c92a5761c70b0f0f5788a86753e4a0eec230a420b35fc.xlsx'),('destatis','statistischer-bericht-pruefungen-2110420237005.xlsx')]:
    found=[r for r in inventory if r['corpus']==corpus and r['name']==name];assert len(found)==1;selected.append(found[0])
manifest_path=BASE/'runtime-original-font-usage-producer-v53-20261201.json';manifest=json.loads(manifest_path.read_text());binary=Path(manifest['runtime'])/'sheetshrink.exe';assert m.native.digest(binary)==manifest['binary_sha256']
m.ROOT=Path('G:/deltasieve-work/post-icde2027/font-usage-v53-confirmed-regression-producer-20261201');assert not m.ROOT.exists();m.ROOT.mkdir();(m.ROOT/'temp').mkdir();(m.ROOT/'input').mkdir()
for row in selected:
    source=Path(row['original']);assert m.native.digest(source)==row['original_sha256'];target=m.ROOT/'input'/row['name'];shutil.copyfile(source,target);assert m.native.digest(target)==row['original_sha256']
m.run_bounded([str(binary),'shrink',str(m.ROOT/'input'),str(m.ROOT/'optimized'),'--rayon-threads','16','--writer-workers','2','--max-active-workbooks','1','--parallel-range-chunk-size','16777216','--largest-first','--batch-report',str(m.ROOT/'batch-report.json')],m.ROOT/'producer.log')
report=json.loads((m.ROOT/'batch-report.json').read_text());assert report['summary']['failed']==0 and report['summary']['skipped']==0
rows=[]
for index,row in enumerate(selected,998001):
    candidate=m.ROOT/'optimized'/row['name'];assert candidate.is_file()
    rows.append({'queue_index':index,'corpus':row['corpus'],'name':row['name'],'original':row['original'],'sheetshrink':str(candidate),'original_sha256':row['original_sha256'],'sheetshrink_sha256':m.native.digest(candidate),'workbook_reduction_percent':100*(1-candidate.stat().st_size/Path(row['original']).stat().st_size),'maximum_worksheet_reduction_percent':None,'worksheet_declaration_issues':[],'diagnostic_scope':'Actual new producer, repeat controls for the previously confirmed chart-format and row-baseline regressions; corpus inventory not replaced.'})
name='font-usage-v53-confirmed-regression-native-20261201';queue=BASE/(name+'-queue.jsonl.gz');assert not queue.exists()
with gzip.open(queue,'wt') as f:
    for row in rows:f.write(json.dumps(row)+'\n')
source_name='pfas-restored-font-anchor-native-control-20261201';summary=json.loads((BASE/(source_name+'-summary.json')).read_text());summary.update(total=2,queue_sha256=m.native.digest(queue),corpora={'enron':1,'destatis':1},scope=rows[0]['diagnostic_scope'])
(BASE/(name+'-summary.json')).write_text(json.dumps(summary,indent=2))
s=(BASE/('run-'+source_name+'.py')).read_text().replace(source_name,name);script=BASE/('run-'+name+'.py');assert not script.exists();script.write_text(s)
print(json.dumps({'producer_completed':True,'candidates':rows}),flush=True)
subprocess.run([sys.executable,str(script)],check=True)
