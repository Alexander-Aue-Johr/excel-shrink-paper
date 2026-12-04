"""Bind native column controls and the actual repeat without waiving failed fixtures."""
import json
from pathlib import Path
from producer_revision_evidence import digest

BASE=Path(__file__).parent
BUILD=BASE/'combined-column-build-proof-2095-20261204.json'
TESTS=BASE/'column-override-test-proof-2094-20261204.json'
PACKAGES=['qualification-v108-worker1-batch0001-next4-20261204', 'qualification-v108-worker1-batch0002-next3-20261204']


def main():
    build=json.loads(BUILD.read_bytes());tests=json.loads(TESTS.read_bytes())
    assert build['tests_sha256']==digest(TESTS) and build['stage_sha256']==tests['stage_sha256']
    assert all(r['returncode']==0 and r['job_counters']['active_processes']==0 for r in tests['results'])
    assert build['build']['returncode']==0 and build['build']['job_counters']['active_processes']==0
    for name,identity in build['files'].items(): assert digest(Path(build['runtime'])/name)==identity
    bindings={str(BUILD):digest(BUILD),str(TESTS):digest(TESTS)}
    records=[];failed=[]
    for package in PACKAGES:
        summary_path=BASE/(package+'-summary.json');summary=json.loads(summary_path.read_bytes())
        assert summary['runtime_manifest_sha256']==digest(BUILD)
        bindings[str(summary_path)]=digest(summary_path)
        root=Path(summary['physical_work_root'])
        for path in sorted(root.glob('case-*/receipt.json')):
            receipt=json.loads(path.read_bytes());bindings[str(path)]=digest(path)
            assert receipt['native']['job_counters']['active_processes']==0
            assert set(receipt['binary_hashes'].values())=={build['binary_sha256']}
            if receipt['status']=='incomplete_requires_investigation':
                assert 'repair_required' in receipt['failure']['error']
                failed.append(dict(receipt=str(path),receipt_sha256=digest(path),reason='generated_fixture_requires_repair_not_an_accepted_control'))
                continue
            assert receipt['status'] in ['completed_no_differences','completed_with_findings']
            assert receipt['native']['returncode']==receipt['retention']['returncode']==0
            assert receipt['retention']['job_counters']['active_processes']==0
            for role in ['original','sheetshrink']: assert digest(receipt[role])==receipt[role+'_sha256']
            report_path=Path(receipt['retained_report']);report=json.loads(report_path.read_bytes())
            bundle_path=report_path.parent/'bundle.json';bundle=json.loads(bundle_path.read_bytes())
            for relative,identity in {'report.json':bundle['report'],**bundle['images'],**bundle.get('artifacts',{})}.items():
                asset=report_path.parent/relative
                assert asset.resolve().is_relative_to(report_path.parent.resolve())
                assert asset.stat().st_size==identity['bytes'] and digest(asset)==identity['sha256']
            assert report['capture_policy']=='targeted-content-grid-v71'
            assert report['check_performance'] == 'not_requested' and report['check_performance_evidence'] is None
            bindings[str(report_path)]=digest(report_path);bindings[str(bundle_path)]=digest(bundle_path)
            records.append(dict(receipt=str(path),receipt_sha256=digest(path),report=str(report_path),report_sha256=digest(report_path),
                bundle_sha256=digest(bundle_path),name=receipt['name'],status=receipt['status'],
                different_regions=receipt['differences'],column_proofs=report['column_override_checks'],
                capture_counts=receipt['capture_counts'],elapsed_seconds=receipt['finished']-receipt['started']))
    assert len(records)==4 and len(failed)==3
    indexed={r['name']:r for r in records}
    assert indexed['equal.xlsx']['different_regions']==0
    assert indexed['wrap-probe.xlsx']['different_regions']==0 and indexed['wrap-probe.xlsx']['column_proofs']==[]
    assert indexed['font-negative.xlsx']['different_regions']==1 and indexed['font-negative.xlsx']['column_proofs']==[]
    actual=indexed['HSI_YB_BayClams_f9da6d3f909e.xlsx']
    assert actual['different_regions']==0 and len(actual['column_proofs'])==1
    repeat_path=BASE/'bayclams-native-repeat-qualification-2101-20261204.json';repeat=json.loads(repeat_path.read_bytes())
    assert repeat['current_receipt_sha256']==actual['receipt_sha256']
    pixel_path=BASE/'native-font-negative-audit-2102-20261204.json';pixels=json.loads(pixel_path.read_bytes())
    assert pixels['different_rgba_pixels']==4648 and pixels['researcher_reviewed'] is False
    assert pixels['receipt_sha256']==indexed['font-negative.xlsx']['receipt_sha256']
    for path in [repeat_path,pixel_path,BASE/'column-native-fixtures-2097-20261204.json',BASE/'column-native-fixtures-2099-20261204.json']:
        bindings[str(path)]=digest(path)
    proof=dict(status='native_column_candidate_and_counterexample_qualified_pending_method_gate',
        binary_sha256=build['binary_sha256'],capture_policy='targeted-content-grid-v71',records=records,
        rejected_fixture_attempts=failed,rust_targeted_passed=327,rust_fixture_dependent_ignored=47,
        actual_method_applications=1,verified_font_negative_pixels=4648,wrap_probe_negative_control_accepted=False,
        llm_inspected_font_crops=True,researcher_reviewed=False,bindings=bindings,
        scope='Native local comparison-method controls only. One exact BayClams timing observation, not a general benchmark. All malformed fixture failures retained. No producer change, automatic corpus credit, public artifact change or48h stability claim.')
    with (BASE/'column-native-qualification-2103-20261204.json').open('x') as stream:json.dump(proof,stream,indent=2)
    print(json.dumps(dict(status=proof['status'],records=len(records),failed_fixture_attempts_retained=len(failed))))


if __name__=='__main__':
    import sys
    if '--qualify' in sys.argv:
        main()
    else:
        import importlib.util
        spec=importlib.util.spec_from_file_location('bounded_file',BASE/'bounded-file-experiment-1315-20261203.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        module.ROOT=Path('I:/deltasieve-work/post-icde2027/native-column-qualification-job-2103-20261204')
        module.native.RESERVES.append(('I',16));module.native.require_resources()
        module.ROOT.mkdir();(module.ROOT/'temp').mkdir()
        module.run([sys.executable,'-X','utf8',str(Path(__file__)),'--qualify'],'native-column-qualification',timeout_seconds=300)

