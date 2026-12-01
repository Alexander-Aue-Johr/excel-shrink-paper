"""Exercise the all-version owned-job-exit gate against real retained comparisons."""
import copy
import gzip
import hashlib
import importlib.util
import json
import tempfile
import time
from pathlib import Path
b=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('coverage',b/'build-coverage-matrix-20261201.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
root=Path(tempfile.mkdtemp(prefix='all-version-native-exit-',dir='G:/deltasieve-work/post-icde2027'))
with gzip.open(b/'qualified-producer-revision-native-20261201.jsonl.gz','rt') as f:
    record=json.loads(next(f))
assert m.current_native_method(record)
cases=['real_v61_both_jobs_closed']
for phase in ['native','retention']:
    raw=Path(record['receipt']).read_bytes();receipt=json.loads(raw)
    receipt[phase]['job_counters']['active_processes']=1
    p=root/(phase+'-nonempty.json');p.write_text(json.dumps(receipt))
    changed=copy.deepcopy(record);changed.update(receipt=str(p),receipt_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    assert m.current_native_method(changed) is False
    cases.append(phase+'_nonempty_rejected')
receipt=json.loads(Path(record['receipt']).read_text());del receipt['retention']['job_counters']
p=root/'missing-counters.json';p.write_text(json.dumps(receipt))
changed=copy.deepcopy(record);changed.update(receipt=str(p),receipt_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
assert m.current_native_method(changed) is False
cases.append('missing_exit_counters_rejected')
rejects=json.loads((b/'producer-reuse-native-exit-eligibility-20261201.json').read_text())['rejected_certificates']
certificates=[]
with gzip.open(b/'qualified-v55-producer-payload-reuse-20261201.jsonl.gz','rt') as f:
    certificates=list(map(json.loads,f))
for rejected in rejects:
    found=next(c['base_record'] for c in certificates if c['base_record']['receipt_sha256']==rejected['receipt_sha256'])
    assert m.current_native_method(found) is False
    cases.append('real_'+found['capture_policy']+'_nonempty_rejected')
legacy=next(c['base_record'] for c in certificates if c['base_record']['capture_policy']=='targeted-content-grid-v43' and m.current_native_method(c['base_record']))
assert m.current_native_method(legacy)
cases.append('real_legacy_v43_closed_jobs_remain_eligible')
proof=dict(created=time.time(),root=str(root),cases=cases,source_sha256=hashlib.sha256((b/'build-coverage-matrix-20261201.py').read_bytes()).hexdigest())
(b/'all-version-native-job-exit-guard-proof-20261201.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(proof,indent=2))
