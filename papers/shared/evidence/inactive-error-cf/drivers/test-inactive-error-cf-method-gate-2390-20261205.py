"""Check real native workflows plus independently invalid workflow/error-exclusion facts."""
import copy
import json
from pathlib import Path
from producer_revision_evidence import digest
from inactive_error_cf_native_method_gate import matches_inactive_error_cf_native_method as matches

BASE=Path(__file__).parent
SOURCE=BASE/'inactive-error-cf-native-qualification-2387-20261205.json'
OUT=BASE/'inactive-error-cf-method-controls-2390-20261205.json'
assert not OUT.exists()
qualification=json.loads(SOURCE.read_bytes())
binary=qualification['binary_sha256'];parameters=dict(binary_sha256=binary,capture_policy='targeted-content-grid-v71')
records=[]
for item in qualification['records']:
    receipt_path=Path(item['receipt']);assert digest(receipt_path)==item['receipt_sha256']
    receipt=json.loads(receipt_path.read_bytes());report_path=Path(item['report']);assert digest(report_path)==item['report_sha256']
    report=json.loads(report_path.read_bytes());bundle=json.loads((report_path.parent/'bundle.json').read_bytes());assert bundle['report']['sha256']==digest(report_path)
    record=dict(status='input_and_bundle_verified',capture_policy=report['capture_policy'],original_sha256=receipt['original_sha256'],candidate_sha256=receipt['sheetshrink_sha256'],rebuilt_comparison_present=True)
    assert matches(record,receipt,report,**parameters)
    records.append((record,receipt,report))
assert len(records)==5
mutations=[
 ('unverified_input','record',['status'],'unverified'),
 ('unknown_record_policy','record',['capture_policy'],'unknown'),
 ('unknown_report_policy','report',['capture_policy'],'unknown'),
 ('unknown_binary','receipt',['binary_hashes'],{'runtime':'0'*64}),
 ('native_failed','receipt',['native','returncode'],1),
 ('native_live','receipt',['native','job_counters','active_processes'],1),
 ('retention_failed','receipt',['retention','returncode'],1),
 ('retention_live','receipt',['retention','job_counters','active_processes'],1),
 ('foreign_original','record',['original_sha256'],'0'*64),
 ('foreign_candidate','record',['candidate_sha256'],'0'*64),
 ('incomplete_inventory','report',['workbook_inventory','complete'],False),
 ('no_paired_comparison','report',['comparisons'],[]),
 ('missing_cf_ledger','report',['conditional_formatting'],None),
 ('missing_cf_decisions','report',['conditional_formatting',0,'decisions'],None),
 ('wrong_cf_lane','report',['conditional_formatting',0,'left'],'SDR'),
 ('not_excluded','report',['conditional_formatting',0,'decisions',0,'outcome'],'capture'),
 ('one_sided_catalogue','report',['conditional_formatting',0,'decisions',0,'catalogue_side'],'left'),
 ('unknown_error_proof','report',['conditional_formatting',0,'decisions',0,'reason'],'constant-error-expression-unknown'),
 ('negative_rule_index','report',['conditional_formatting',0,'decisions',0,'block_index'],-1),
 ('empty_application','report',['conditional_formatting',0,'decisions',0,'sqref'],''),
 ('unresolved_application','report',['conditional_formatting',0,'decisions',0,'sqref'],'OFFSET(A1,1,0)'),
 ('invalid_extent','report',['conditional_formatting',0,'decisions',0,'comparison_extent','bottom'],1048577),
]
for field in ['changed_inputs','referenced_input_changes','referenced_formula_observations','formula_input_observations','layout_rows']:
    mutations.append(('uncertain_'+field,'report',['conditional_formatting',0,'decisions',0,field],1))
    mutations.append(('boolean_'+field,'report',['conditional_formatting',0,'decisions',0,field],False))
error_pair,error_decision=next((pi,di) for pi,pair in enumerate(records[0][2]['conditional_formatting']) for di,decision in enumerate(pair['decisions']) if decision['reason']=='constant-error-expression-never-applies')
rejected=[]
for label,target,path,value in mutations:
    path=list(path)
    if len(path)>1 and path[0]=='conditional_formatting':
        path[1]=error_pair
        if len(path)>3 and path[2]=='decisions':path[3]=error_decision
    record,receipt,report=copy.deepcopy(records[0]);container={'record':record,'receipt':receipt,'report':report}[target]
    for key in path[:-1]:container=container[key]
    container[path[-1]]=value
    assert not matches(record,receipt,report,**parameters),label
    rejected.append(label)
proof=dict(status='five_actual_workflows_and_invalid_method_bindings_checked',positive_controls=5,negative_controls_rejected=rejected,
           helper_sha256=digest(BASE/'inactive_error_cf_native_method_gate.py'),column_helper_sha256=digest(BASE/'column_native_method_gate.py'),
           base_helper_sha256=digest(BASE/'paired_native_method_gate.py'),script_sha256=digest(Path(__file__)),bindings={str(SOURCE):digest(SOURCE)},
           scope='Pure receipt/decision sanity controls. Exact runtime/source and native qualification remain independently pinned; this does not evaluate formulas or create comparisons.')
OUT.write_text(json.dumps(proof,indent=2),encoding='utf-8');print('positive',5,'negative',len(rejected))
