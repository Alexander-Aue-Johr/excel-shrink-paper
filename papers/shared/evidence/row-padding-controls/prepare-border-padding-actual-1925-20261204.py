"""Generate and queue the actual border-padding producer output for native qualification."""
import gzip
import hashlib
import importlib.util
import json
import shutil
import sys
import zipfile
from pathlib import Path
from native_attempt_inputs import validate_assignment

BASE = Path(__file__).parent
ROOT = Path('V:/deltasieve-work/post-icde2027/border-padding-actual-output-1925-20261204')
BUILD = BASE/'border-padding-producer-build-proof-1919-20261204.json'
SOURCE_RECEIPT = Path('V:/deltasieve-work/post-icde2027/production-v106-worker2-batch0004-resume-20261204/case-029321/receipt.json')
TEMPLATE = 'production-v106-worker1-batch0007-next3-20261204'
NEW = 'production-v106-worker1-batch0009-next1-20261204'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    assert not ROOT.exists()
    build = json.loads(BUILD.read_bytes())
    assert build['build']['returncode'] == 0 and build['build']['job_counters']['active_processes'] == 0
    binary = Path(build['binary'])
    assert digest(binary) == build['binary_sha256']
    source = json.loads(SOURCE_RECEIPT.read_bytes())
    for role in ('original','sheetshrink'):
        assert digest(Path(source[role])) == source[role+'_sha256']
    (ROOT/'inputs').mkdir(parents=True)
    (ROOT/'temp').mkdir()
    shutil.copyfile(source['original'],ROOT/'inputs'/source['name'])
    spec=importlib.util.spec_from_file_location('bounded_file',BASE/'bounded-file-experiment-1315-20261203.py')
    bounded=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bounded)
    bounded.ROOT=ROOT
    bounded.run([str(binary),'shrink',str(ROOT/'inputs'),str(ROOT/'optimized'),
                 '--rayon-threads','2','--writer-workers','1','--max-active-workbooks','1',
                 '--batch-report',str(ROOT/'producer-report.json')], 'produce-actual-output', timeout_seconds=600)
    candidate=ROOT/'optimized'/source['name']
    with zipfile.ZipFile(source['sheetshrink']) as old, zipfile.ZipFile(candidate) as new:
        assert set(old.namelist()) == set(new.namelist())
        changed=[name for name in old.namelist() if old.read(name)!=new.read(name)]
        assert len(changed)==19 and all(name.startswith('xl/worksheets/') and name.endswith('.xml') for name in changed)
        for part in changed:
            assert b'thickTop="1"' in new.read(part)
    assignment=dict(queue_index=867000,corpus='diagnostic',name=source['name'],
        original=source['original'],original_sha256=source['original_sha256'],
        sheetshrink=str(candidate),sheetshrink_sha256=digest(candidate),
        diagnostic_provenance=dict(control_type='actual_border_padding_producer_candidate',
            source_corpus=source['corpus'],source_name=source['name'],
            previous_candidate_sha256=source['sheetshrink_sha256'],
            producer_binary_sha256=build['binary_sha256'],build_proof_sha256=digest(BUILD),
            changed_parts=changed,scope='Actual newly generated candidate; no automatic corpus admission.'))
    validate_assignment(assignment)
    summary=json.loads((BASE/(TEMPLATE+'-summary.json')).read_bytes())
    template=BASE/('run-'+TEMPLATE+'.py')
    assert digest(template)==summary['launcher_template_sha256']
    launcher=BASE/('run-'+NEW+'.py')
    queue=BASE/(NEW+'-queue.jsonl.gz')
    summary_path=BASE/(NEW+'-summary.json')
    work_root=Path('V:/deltasieve-work/post-icde2027')/NEW
    assert not any(p.exists() for p in (launcher,queue,summary_path,work_root))
    launcher.write_text(template.read_text().replace(TEMPLATE,NEW),encoding='utf-8')
    with gzip.open(queue,'xt',encoding='utf-8') as stream:
        stream.write(json.dumps(assignment)+'\n')
    summary.update(total=1,corpora={'diagnostic':1},queue_sha256=digest(queue),
                   launcher_template_sha256=digest(launcher),physical_work_root=str(work_root),
                   original_path_link=str(Path('G:/deltasieve-work/post-icde2027')/NEW),
                   scope='Actual producer1919 output qualification; no corpus admission before native proof.')
    summary_path.write_text(json.dumps(summary,indent=2),encoding='utf-8')
    work_root.mkdir()
    proof=dict(status='actual_output_prepared_not_native_qualified',assignment=assignment,
               source_receipt_sha256=digest(SOURCE_RECEIPT),build_proof_sha256=digest(BUILD))
    (ROOT/'preparation.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps(dict(package=NEW,candidate_sha256=digest(candidate),changed_parts=len(changed))))


if __name__=='__main__':
    main()
