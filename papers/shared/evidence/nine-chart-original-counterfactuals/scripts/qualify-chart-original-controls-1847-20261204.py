"""Bind closed original-only controls to their source and actual chart findings."""
import gzip
import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path
BASE=Path(__file__).parent
PACKAGE='production-v97-worker1-batch0018-next6-20261204'
ROOT=Path('V:/deltasieve-work/post-icde2027')/PACKAGE
OUT=BASE/'chart-original-controls-qualification-1847-20261204.json'

def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    assert not OUT.exists()
    spec=importlib.util.spec_from_file_location('archive',BASE/'qualify-archive-evidence-20261201.py')
    archive=importlib.util.module_from_spec(spec);spec.loader.exec_module(archive)
    summary=json.loads((BASE/(PACKAGE+'-summary.json')).read_bytes())
    queue_path=BASE/(PACKAGE+'-queue.jsonl.gz');assert sha(queue_path)==summary['queue_sha256']
    assert sha(BASE/('run-'+PACKAGE+'.py'))==summary['launcher_template_sha256']
    with gzip.open(queue_path,'rt',encoding='utf-8') as stream:queue={r['queue_index']:r for r in map(json.loads,stream)}
    assert len(queue)==6
    records=[]
    for path in sorted(ROOT.glob('case-*/receipt.json')):
        receipt=json.loads(path.read_bytes());assigned=queue[receipt['queue_index']]
        for field in ['corpus','name','original_sha256','sheetshrink_sha256']:assert receipt[field]==assigned[field]
        assert receipt['status']=='completed_no_differences'
        assert set(receipt['binary_hashes'].values())=={summary['runtime_binary_sha256']}
        for phase in ['native','retention']:assert receipt[phase]['returncode']==0 and receipt[phase]['job_counters']['active_processes']==0
        for role in ['original','sheetshrink']:assert sha(receipt[role])==receipt[role+'_sha256']
        with zipfile.ZipFile(receipt['original']) as a,zipfile.ZipFile(receipt['sheetshrink']) as b:
            assert a.namelist()==b.namelist();assert all(a.read(n)==b.read(n) for n in a.namelist())
        actual_path=Path(assigned['diagnostic_provenance']['actual_receipt']);assert sha(actual_path)==assigned['diagnostic_provenance']['actual_receipt_sha256']
        actual=json.loads(actual_path.read_bytes());assert actual['original_sha256']==receipt['original_sha256']
        reports=[]
        for source in [actual,receipt]:
            report_path=Path(source['retained_report']);archive.verify_bundle(report_path)
            report=json.loads(report_path.read_bytes())
            pair,=[p for p in report['comparisons'] if (p['left'],p['right'])==('OR','SDR')]
            reports.append((report_path,pair))
        actual_report,actual_pair=reports[0];control_report,control_pair=reports[1]
        controls={(c['sheet'],c['chart']):c for c in control_pair['charts']}
        charts=[]
        for chart in actual_pair['charts']:
            if not chart.get('pixels_differ'):continue
            counterpart=controls[(chart['sheet'],chart['chart'])]
            assert counterpart['pixels_compared'] is True
            chart_images=[]
            for report_path,entry in [(actual_report,chart),(control_report,counterpart)]:
                images=[]
                for field in ['left_image','right_image']:
                    image=report_path.parent/entry[field];assert image.resolve().is_relative_to(report_path.parent.resolve())
                    images.append({'path':str(image),'sha256':sha(image)})
                chart_images.append(images)
            charts.append({'sheet':chart['sheet'],'chart':chart['chart'],'actual_and_control_images':chart_images})
        records.append({'receipt':str(path),'receipt_sha256':sha(path),'actual_receipt':str(actual_path),'actual_receipt_sha256':sha(actual_path),'charts':charts,'report':str(control_report),'report_sha256':sha(control_report),'elapsed_seconds':receipt['finished']-receipt['started']})
    assert len(records)==6 and sum(len(r['charts']) for r in records)==18
    proof={'status':'six_original_only_controls_inputs_bundles_and_closed_jobs_verified','records':records,'researcher_reviewed':False,'visual_review_required':True,'scope':'Original payload versus comment-only copy. Original-only equality does not establish equivalence of the SheetShrink output or an exclusive causal explanation.'}
    OUT.write_text(json.dumps(proof,indent=2),encoding='utf-8');print(json.dumps({'status':proof['status'],'records':len(records),'sha256':sha(OUT)}))

if __name__=='__main__':main()
