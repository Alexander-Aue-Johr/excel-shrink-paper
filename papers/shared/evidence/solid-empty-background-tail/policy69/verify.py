"""Verify retained qualification evidence without launching Excel."""
import gzip
import hashlib
import json
import os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if os.name=='nt' and not str(ROOT).startswith('\\\\?\\'):
    ROOT=Path('\\\\?\\'+str(ROOT))


def local(relative):
    path=Path(relative)
    if path.is_absolute() or '..' in path.parts:
        raise ValueError('Package path escapes evidence root')
    return ROOT / path


def read(relative):
    return json.loads(local(relative).read_text(encoding='utf-8-sig'))


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    manifest=read('files.json')
    for name,expected in manifest['files'].items():
        path=local(name)
        assert path.stat().st_size==expected['bytes'] and digest(path)==expected['sha256'],name
    runtime=read('runtime-manifest.json')
    admission=read('runtime-admission.json')
    assert runtime['capture_policy']==admission['capture_policy']=='targeted-content-grid-v69'
    assert digest(local('runtime-manifest.json'))==admission['build_manifest_sha256']
    assert digest(local('combined-proof.json'))==admission['qualification_proof_sha256']
    combined=read('combined-proof.json')
    assert digest(local('native-proof.json'))==combined['native_proof_sha256']
    assert digest(local('painted-proof.json'))==combined['painted_proof_sha256']
    assert digest(local('static-audit.json'))==combined['static_audit_sha256']
    assert digest(local('targeted-tests.json'))==combined['targeted_tests_sha256']
    for source in read('source-index.json'):
        assert digest(local(source['path']))==source['sha256']==runtime['source_hashes'][source['manifest_source_key']]
    tests=read('targeted-tests.json')
    assert tests['targeted_suite_passed'] and tests['returncode']==0 and tests['job_counters']['active_processes']==0
    assert hashlib.sha256(gzip.decompress(local('targeted-tests.log.gz').read_bytes())).hexdigest()==tests['log_sha256']
    proof=read('native-proof.json')
    blue=read('painted-proof.json')
    controls={row['label']:row for row in proof['controls']+[blue['result']]}
    index=read('native-index.json')
    assert len(controls)==len(index)==13
    inputs={row['label']:row for row in read('input-index.json')}
    for row in index:
        expected=controls[row['label']]
        assert row['report_sha256']==expected['report_sha256']==digest(local(row['report']))
        for phase in ['native','retention']:
            assert row[phase]==expected[phase]
            assert row[phase]['returncode']==0 and row[phase]['job_counters']['active_processes']==0
        report=read(row['report'])
        assert report['capture_policy']=='targeted-content-grid-v69' and report['status']=='completed_with_limitations'
        bundle_path=str(Path(row['report']).with_name('bundle.json'))
        bundle=read(bundle_path)
        for name,identity in {'report.json':bundle['report'],**bundle['images'],**bundle['artifacts']}.items():
            path=local(str(Path(row['report']).parent / name))
            assert path.stat().st_size==identity['bytes'] and digest(path)==identity['sha256']
        for variant,identity in inputs[row['label']]['variants'].items():
            assert digest(local(identity['path']))==identity['sha256']
            if identity['raw_result_identity_present']:
                assert identity['sha256']==expected[variant+'_sha256']
        assert inputs[row['label']]['variants']['original']['sha256']==report['workbook_inventory']['original_sha256']
        differences=report['portable_report']['different_regions']
        if row['label'] in ['same-solid-empty-tail','same-fill-gridlines-off']:
            assert differences==0 and report['capture_counts'].get('OR',0)==0
            assert any(r['solid_empty_row_tail_excluded'] for r in report['content_coverage'])
        elif row['label'] in ['default-hidden-styled','default-hidden-bare']:
            assert report['capture_counts'].get('OR',0)>0
            assert any(d['before']>0 and d['after']==0 for check in report['height_checks'] for d in check['differences'])
        elif row['label']=='finance-real-input':
            assert differences==0 and 0<report['capture_counts']['OR']<2317
        else:
            assert differences>0
    print(json.dumps({'status':'verified','native_workflows':13,'static_pairs':15,'files':len(manifest['files']),'scope':'Portable retained-evidence verification only. No Excel execution, exhaustive whole-grid equality, corpus completion, human review or48hour stability claim.'}))


if __name__=='__main__':
    main()
