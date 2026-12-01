"""Exercise two actual comparison processes sharing exactly four profile slots."""
from pathlib import Path
import gzip,importlib.util,json,subprocess,sys,time
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK=Path('G:/deltasieve-work/post-icde2027')
spec=importlib.util.spec_from_file_location('bounded',BASE/'run-pfas-resave-before-shrink-20261201.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
manifest_path=BASE/'runtime-profile-capacity-v58-20261201.json'
manifest=json.loads(manifest_path.read_text())
assert m.native.digest(Path(manifest['runtime'])/'deltasieve.exe')==manifest['binary_sha256']
with gzip.open(BASE/'all-corpus-validation-inventory-20261201.jsonl.gz','rt',encoding='utf-8') as stream:
 row=next(r for r in map(json.loads,stream) if r['name']=='Congress Run Taxa Data Final_81a3feb23ce5.xlsx')
shared=WORK/'profile-capacity-v58-concurrent-profiles-20261201'
assert not shared.exists()
template=(BASE/'run-empty-consolidation-v56-native-20261201.py').read_text(encoding='utf-8')
children=[];queues=[]
for index in (1,2):
 name=f'profile-capacity-v58-concurrent-{index}-20261201'
 entry=dict(row,queue_index=994000+index,diagnostic_scope='Isolated two-process shared-four-slot native control; active cohort unchanged.')
 queue=BASE/(name+'-queue.jsonl.gz');assert not queue.exists()
 with gzip.open(queue,'wt',encoding='utf-8') as stream:stream.write(json.dumps(entry)+'\n')
 summary=json.loads((BASE/'empty-consolidation-v56-native-20261201-summary.json').read_text())
 summary.update(total=1,queue_sha256=m.native.digest(queue),shared_profile_pool=str(shared),profile_slot_limit=4,worker_count=2,corpora={'datagov':1},scope=entry['diagnostic_scope'],runtime_binary_sha256=manifest['binary_sha256'],runtime_manifest_sha256=m.native.digest(manifest_path))
 (BASE/(name+'-summary.json')).write_text(json.dumps(summary,indent=2))
 text=template.replace('empty-consolidation-v56-native-20261201',name).replace('runtime-empty-consolidation-v56-20261201','runtime-profile-capacity-v58-20261201').replace('isolated_empty_consolidation_native_qualification_pending','isolated_profile_capacity_native_fault_qualification_pending')
 text=text.replace("EXCEL_SHRINK_CAPTURE_DIR=str(ASSETS),","EXCEL_SHRINK_CAPTURE_DIR=str(ASSETS), EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY='4',")
 script=BASE/('run-'+name+'.py');assert not script.exists();script.write_text(text,encoding='utf-8')
 log=(BASE/(name+'.log')).open('wb');process=subprocess.Popen([sys.executable,str(script)],stdout=log,stderr=subprocess.STDOUT)
 children.append((process,log,name));queues.append(entry)
started=time.time();overlap=[]
while any(p.poll() is None for p,_,_ in children):
 assert time.time()-started<1200,'Native concurrency control wait exceeded; inspect owned children'
 slots=list(shared.glob('slot-*'));assert len(slots)<=4
 markers=[]
 for slot in slots:
  try:
   marker=json.loads((slot/'in-use').read_text());markers.append(dict(profile=str(slot),**marker))
  except (FileNotFoundError,json.JSONDecodeError):pass
 if len(markers)==4 and len({x.get('owner_pid') for x in markers})==2 and not overlap:
  for marker in markers:
   owner=m.psutil.Process(marker['owner_pid']);assert abs(owner.create_time()*1000-marker['owner_started_ms'])<20
  overlap.append(dict(observed=time.time(),markers=markers))
 time.sleep(0.5)
records=[]
for process,log,name in children:
 log.close();assert process.returncode==0,name
 root=WORK/name
 cases=list(root.glob('case-*'));assert len(cases)==1
 case=cases[0]
 receipt_path=case/'receipt.json';receipt=json.loads(receipt_path.read_text(encoding='utf-8'))
 assert receipt['status']=='completed_no_differences'
 assert receipt['native']['job_counters']['active_processes']==receipt['retention']['job_counters']['active_processes']==0
 report_path=case/'retained/report.json';report=json.loads(report_path.read_text(encoding='utf-8'))
 assert report['portable_report']['different_regions']==0
 records.append(dict(name=name,receipt=str(receipt_path),receipt_sha256=m.native.digest(receipt_path),report_sha256=m.native.digest(report_path),captures=report['capture_counts']))
assert overlap,'Did not observe two live owners occupying all four slots'
assert len(list(shared.glob('slot-*')))==4 and not list(shared.glob('slot-*/in-use'))
proof=dict(status='two_native_processes_shared_four_slots_passed',finished=time.time(),manifest_sha256=m.native.digest(manifest_path),binary_sha256=manifest['binary_sha256'],overlap=overlap,records=records,scope='Two concurrent native comparisons with one shared pool; not a 48-hour proof or a human review.')
(BASE/'profile-capacity-v58-concurrent-native-proof-20261201.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof),flush=True)
