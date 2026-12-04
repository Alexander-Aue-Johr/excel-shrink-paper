"""Bind successful corrected native controls and actual fiber repeat, retaining weak first fixtures."""
import json
from pathlib import Path
from producer_revision_evidence import digest

BASE=Path(__file__).parent
OUT=BASE/'inactive-error-cf-native-qualification-2387-20261205.json'
BUILD=BASE/'inactive-error-cf-build-proof-2380-20261204.json'
TESTS=BASE/'inactive-error-cf-test-proof-2378-20261204.json'
assert not OUT.exists()
build=json.loads(BUILD.read_bytes());tests=json.loads(TESTS.read_bytes())
assert digest(TESTS)==build['tests_sha256']
assert all(r['returncode']==0 and r['job_counters']['active_processes']==0 for r in tests['results'])
bindings={str(BUILD):digest(BUILD),str(TESTS):digest(TESTS),str(BASE/'inactive-error-cf-source-stage-2377-20261204.json'):digest(BASE/'inactive-error-cf-source-stage-2377-20261204.json')}
root=Path('I:/deltasieve-work/post-icde2027')
records=[]
for package,case in [('qualification-v109-worker1-inactive-error-cf-batch2-20261205',str(n)) for n in range(882010,882014)]+[('qualification-v109-worker1-inactive-error-cf-20261205','882014')]:
    p=root/package/('case-'+case)/'receipt.json';receipt=json.loads(p.read_bytes())
    expected=receipt['diagnostic_provenance']['expected'];assert expected in ['no_differences','visual_difference','inspect']
    assert receipt['status'] in ['completed_no_differences','completed_with_findings']
    if expected=='no_differences':assert receipt['differences']==0
    if expected=='visual_difference':assert receipt['differences']>0
    if expected=='inspect':assert receipt['differences']==0
    for phase in ['native','retention']:assert receipt[phase]['returncode']==0 and receipt[phase]['job_counters']['active_processes']==0
    assert set(receipt['binary_hashes'].values())=={build['binary_sha256']}
    report_path=Path(receipt['retained_report']);report=json.loads(report_path.read_bytes())
    assert any(c['left']=='OR' and c['right']=='SDR' for c in report['comparisons'])
    assert receipt['capture_counts']['OR']>0 and receipt['capture_counts']['SDR']>0
    for role in ['original','sheetshrink']:assert digest(receipt[role])==receipt[role+'_sha256']
    metrics=[d['metrics'] for d in report['portable_report']['diagnostics'].values()]
    changed_pixels=sum(m['changed_pixels'] for m in metrics)
    if expected=='visual_difference':assert changed_pixels>0
    for artifact in [p,report_path,report_path.parent/'bundle.json']:bindings[str(artifact)]=digest(artifact)
    decisions=[d for pair in report['conditional_formatting'] for d in pair['decisions'] if d['reason']=='constant-error-expression-never-applies']
    assert all(d['outcome']=='excluded' and d['catalogue_side']=='both' for d in decisions)
    records.append(dict(package=package,case=case,name=receipt['name'],expected=expected,receipt=str(p),receipt_sha256=digest(p),report=str(report_path),report_sha256=digest(report_path),original_sha256=receipt['original_sha256'],candidate_sha256=receipt['sheetshrink_sha256'],status=receipt['status'],different_regions=receipt['differences'],changed_pixels=changed_pixels,capture_counts=receipt['capture_counts'],seconds=receipt['finished']-receipt['started'],new_error_exclusion_decisions=len(decisions)))
weak=[]
for p in (root/'qualification-v109-worker1-inactive-error-cf-20261205').glob('case-*/receipt.json'):
    r=json.loads(p.read_bytes())
    if r['queue_index']==882014:continue
    bindings[str(p)]=digest(p)
    weak.append(dict(receipt=str(p),receipt_sha256=digest(p),name=r['name'],status=r['status'],note='First fixture set retained. Its lower-priority fill rendered black and hid the 7-to-8 change, so the intended value counterexample was not visually observable. Corrected fixtures use explicit matching foreground/background colors.'))
proof=dict(status='corrected_native_error_cf_controls_and_real_pair_qualified_pending_method_gate',binary_sha256=build['binary_sha256'],rust_targeted_passed=76,records=records,superseded_first_fixture_attempts=weak,bindings=bindings,researcher_reviewed=False,scope='Four actual corrected synthetic native comparisons and one actual Original-versus-current-SheetShrink fiber comparison. Human review, production admission, general timing benchmark, corpus completion and baseline full runtime are not claimed. Source compile-failed candidate2374 and its logs remain separate and unchanged.')
OUT.write_text(json.dumps(proof,indent=2),encoding='utf-8');print(json.dumps([dict(name=r['name'],status=r['status'],pixels=r['changed_pixels'],captures=r['capture_counts'],seconds=r['seconds']) for r in records]))
