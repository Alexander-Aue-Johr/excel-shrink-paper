"""Check that revision reconciliation preserves review and observation scope."""
import copy
import hashlib
import importlib.util
import json
import time
from pathlib import Path
b=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('revision',b/'build-producer-revision-coverage-20261201.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
base=dict(worksheets=[dict(name='Sheet1')])
item=dict(different_regions=0,sheet_observations={'Sheet1':dict(pixel_comparisons=2,differences=0,unproved_capture_extent_exclusions=0)})
cases=[]
r=copy.deepcopy(base);m.attach_observations(r,[item],True)
assert r['sheetshrink_validation_status']=='producer_payload_reused_native_no_differences'
assert r['worksheets'][0]['validation_status']=='payload_reused_native_captures_no_differences'
cases.append('payload_reuse_is_distinct_from_new_native_execution')
changed=copy.deepcopy(item);changed['different_regions']=1;changed['sheet_observations']['Sheet1']['differences']=1
r=copy.deepcopy(base);m.attach_observations(r,[changed],True)
assert r['sheetshrink_validation_status']=='producer_payload_reused_native_with_findings'
assert r['worksheets'][0]['validation_status']=='visual_review_required'
cases.append('raw_findings_remain_review_required')
extent=copy.deepcopy(item);extent['sheet_observations']['Sheet1']['unproved_capture_extent_exclusions']=1
r=copy.deepcopy(base);m.attach_observations(r,[extent],True)
assert r['sheetshrink_validation_status']=='producer_revision_native_capture_extent_requires_review'
cases.append('unproved_extent_not_accepted_as_zero_difference')
r=copy.deepcopy(base);m.attach_observations(r,[dict(different_regions=0,sheet_observations={})],True)
assert r['worksheets'][0]['pixel_comparisons_recorded']==0
assert r['worksheets'][0]['validation_status']=='qualified_native_workflow_no_pixel_observation'
cases.append('no_pixel_observation_is_not_an_equal_capture')
r=copy.deepcopy(base);r['worksheets'][0]['issue']='unresolved';m.attach_observations(r,[item],False)
assert r['sheetshrink_validation_status']=='producer_revision_native_done_sheet_declarations_unresolved'
cases.append('sheet_declaration_problem_remains_unresolved')
proof=dict(created=time.time(),cases=cases,source_sha256=hashlib.sha256((b/'build-producer-revision-coverage-20261201.py').read_bytes()).hexdigest())
(b/'producer-revision-coverage-scope-guard-proof-20261201.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(proof,indent=2))
