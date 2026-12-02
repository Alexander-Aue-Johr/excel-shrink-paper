import gzip,json,hashlib,time
from pathlib import Path
b=Path(r'J:\deltasieve-work\post-icde2027\paper-aligned')
def load(n):
 return {(r['corpus'],r['name']):r for r in map(json.loads,gzip.open(b/n,'rt',encoding='utf-8'))}
a=load('coverage-matrix-column-geometry-v73-20261202-r4.jsonl.gz'); c=load('coverage-matrix-column-geometry-v73-20261202-r6.jsonl.gz')
def fingerprint(x):return json.dumps(x,sort_keys=True,ensure_ascii=False)
assert a.keys()==c.keys()
count=0; historical=0
for key,old in a.items():
 new=c[key]
 all_obs=new.get('evidence_candidates',[])+new.get('unqualified_observation_history',[])
 observed={fingerprint(x) for x in all_obs}
 for item in old.get('evidence_candidates',[]):
  assert fingerprint(item) in observed,key
  count+=1
 historical+=len(new.get('unqualified_observation_history',[]))
 if old.get('native_identity_evidence'):
  assert old['native_identity_evidence'] in [new.get('native_identity_evidence')]+new.get('native_identity_history',[]),key
proof={'status':'passed','created':time.time(),'rows':len(a),'prior_observations_retained':count,'explicit_historical_observations':historical,'history_counts_as_current_coverage':False,'output_sha256':hashlib.sha256((b/'coverage-matrix-column-geometry-v73-20261202-r6.jsonl.gz').read_bytes()).hexdigest()}
(b/'coverage-v73-r4-r6-retention-audit-20261202.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof))
