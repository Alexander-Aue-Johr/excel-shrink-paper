"""Prepare fragment-failure retries and foreign-pane preservation controls on runtime107."""
import gzip
import json
from pathlib import Path
from native_attempt_inputs import validate_assignment
from producer_revision_evidence import digest

BASE=Path(__file__).parent
TEMPLATE='production-v106-worker1-batch0007-next3-20261204'
FOREIGN='production-v106-worker1-batch0002-next4-20261204'
NEW='production-v107-worker1-batch0001-next6-20261204'
ROOT=Path('V:/deltasieve-work/post-icde2027')/NEW
BUILD=BASE/'taskpane-fragment-build-proof-1936-20261204.json'


def main():
    build=json.loads(BUILD.read_bytes())
    assert build['status']=='isolated_taskpane_fragment_built_pending_native_qualification'
    assert build['build']['returncode']==0 and build['build']['job_counters']['active_processes']==0
    for name,identity in build['files'].items():
        assert digest(Path(build['runtime'])/name)==identity
    package_tests=BASE/'taskpane-fragment-package-tests-1934-20261204.json'
    tests=json.loads(package_tests.read_bytes())
    assert len(tests['outcomes'])==11 and all(test['passed'] for test in tests['outcomes'])
    assert tests['module_sha256']==build['files']['office-capture/CaptureTaskpanePackage.psm1']
    assignments=[]
    failed_root=Path('V:/deltasieve-work/post-icde2027/production-v106-worker2-batch0004-resume-20261204')
    for case in (2709,9569):
        receipt_path=failed_root/f'case-{case:06d}'/'receipt.json'
        receipt=json.loads(receipt_path.read_bytes())
        assert receipt['status']=='incomplete_requires_investigation'
        assert 'Taskpane target leaves the package' in receipt['failure']['error']
        assignment={key:receipt[key] for key in ('name','original','original_sha256','sheetshrink','sheetshrink_sha256')}
        assignment.update(corpus='diagnostic',queue_index=868000+len(assignments),
            diagnostic_provenance=dict(control_type='untouched_fragment_failure_retry',
                source_corpus=receipt['corpus'],source_name=receipt['name'],
                prior_failed_receipt=str(receipt_path),prior_failed_receipt_sha256=digest(receipt_path),
                scope='Private runtime qualification; prior failure remains retained. No automatic corpus coverage.'))
        assignments.append(assignment)
    foreign_summary=json.loads((BASE/(FOREIGN+'-summary.json')).read_bytes())
    foreign_queue=BASE/(FOREIGN+'-queue.jsonl.gz')
    assert digest(foreign_queue)==foreign_summary['queue_sha256']
    with gzip.open(foreign_queue,'rt',encoding='utf-8') as stream:
        foreign=list(map(json.loads,stream))
    assert len(foreign)==4
    for assignment in foreign:
        assignment['queue_index']=868000+len(assignments)
        assignment['diagnostic_provenance']=dict(control_type='runtime107_foreign_taskpane_repeat',
            prior_queue_sha256=digest(foreign_queue),scope='Exact prior foreign-pane pairs; runtime preservation qualification only, no automatic corpus coverage.')
        assignments.append(assignment)
    for assignment in assignments:
        validate_assignment(assignment)
        for role in ('original','sheetshrink'):
            assert digest(Path(assignment[role]))==assignment[role+'_sha256']
    summary=json.loads((BASE/(TEMPLATE+'-summary.json')).read_bytes())
    template=BASE/('run-'+TEMPLATE+'.py')
    assert digest(template)==summary['launcher_template_sha256']
    launcher=BASE/('run-'+NEW+'.py')
    queue=BASE/(NEW+'-queue.jsonl.gz')
    summary_path=BASE/(NEW+'-summary.json')
    assert not any(path.exists() for path in (ROOT,launcher,queue,summary_path))
    text=template.read_text().replace(TEMPLATE,NEW)
    text=text.replace('color-scale-extent-runtime-v106-1804-20261204','taskpane-fragment-runtime-v107-1936-20261204')
    text=text.replace('color-scale-extent-build-proof-1804-20261204.json','taskpane-fragment-build-proof-1936-20261204.json')
    text=text.replace('isolated_color_scale_extent_built_pending_native_qualification','isolated_taskpane_fragment_built_pending_native_qualification')
    text=text.replace('isolated_color_scale_extent_candidate_not_production_admitted','isolated_fragment_ownership_scan_candidate_not_production_admitted')
    compile(text,str(launcher),'exec')
    launcher.write_text(text,encoding='utf-8')
    with gzip.open(queue,'xt',encoding='utf-8') as stream:
        for assignment in assignments:
            stream.write(json.dumps(assignment)+'\n')
    summary.update(total=6,corpora={'diagnostic':6},queue_sha256=digest(queue),
        launcher_template_sha256=digest(launcher),physical_work_root=str(ROOT),
        original_path_link=str(Path('G:/deltasieve-work/post-icde2027')/NEW),
        runtime_binary_sha256=build['binary_sha256'],runtime_manifest_sha256=digest(BUILD),
        package_test_proof_sha256=digest(package_tests),
        scope='Runtime107 two exact cleanup-failure retries and four foreign-pane preservation pairs. No general admission, corpus credit or researcher review.')
    summary_path.write_text(json.dumps(summary,indent=2),encoding='utf-8')
    ROOT.mkdir()
    print(json.dumps(dict(status='prepared_not_run',package=NEW,count=len(assignments))))


if __name__=='__main__':
    main()
