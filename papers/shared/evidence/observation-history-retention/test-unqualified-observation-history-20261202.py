import importlib.util, json, copy, hashlib, time
from pathlib import Path
base=Path(r'J:\deltasieve-work\post-icde2027\paper-aligned')
spec=importlib.util.spec_from_file_location('coverage_revision',base/'build-producer-revision-coverage-20261201.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
inspection=json.loads((base/'coverage-v73-r4-r5-history-inspection-20261202.json').read_text())
items=inspection['missing_from_current_selection']
assert items
assert all(x['observation']['methodology_status']=='requires_scope_and_policy_qualification' for x in items)
for case in items:
    original=copy.deepcopy(case['observation'])
    row={'evidence_candidates':[copy.deepcopy(original)],'original_sha256':original['original_sha256'],'sheetshrink_sha256':original['candidate_sha256']}
    m.retain_unqualified_observation_history(row)
    assert row['unqualified_observation_history']==[original]
    row['evidence_candidates']=m.merge_current_observations(row['evidence_candidates'],[],row)
    assert row['evidence_candidates']==[]
    m.retain_unqualified_observation_history(row)
    assert row['unqualified_observation_history']==[original]
    assert not row['unqualified_observation_history'][0]['researcher_reviewed']
proof={'status':'passed','created':time.time(),'real_historical_observations_tested':len(items),'methods':sorted({x['observation']['methodology_status'] for x in items}),'current_coverage_promoted':False,'researcher_review_promoted':False,'helper_sha256':hashlib.sha256((base/'build-producer-revision-coverage-20261201.py').read_bytes()).hexdigest()}
(base/'unqualified-observation-history-checks-20261202.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(proof))
