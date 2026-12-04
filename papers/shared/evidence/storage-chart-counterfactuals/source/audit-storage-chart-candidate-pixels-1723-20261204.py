"""Compare decoded chart pixels across the real pair and two candidate-only controls."""
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image

BASE=Path(__file__).parent
OUTPUT=Path('V:/deltasieve-work/post-icde2027/storage-chart-candidate-pixels-1723-20261204')
ACTUAL=Path('V:/deltasieve-work/post-icde2027/production-v97-worker2-batch0005-next300-20261204/case-002640/receipt.json')
CONTROLS=Path('V:/deltasieve-work/post-icde2027/production-v97-worker1-batch0008-next2-20261204')

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def pair(receipt_path):
    receipt=json.loads(receipt_path.read_bytes())
    for phase in ('native','retention'):
        assert receipt[phase]['returncode']==0 and receipt[phase]['job_counters']['active_processes']==0
    report_path=Path(receipt['retained_report'])
    report=json.loads(report_path.read_bytes())
    findings=[finding for comparison in report['comparisons'] if (comparison['left'],comparison['right'])==('OR','SDR') for finding in comparison['charts'] if finding['sheet']=='Storage Chart']
    assert len(findings)==1
    arrays=[]
    bindings=[]
    for side in ('left_image','right_image'):
        path=report_path.parent/findings[0][side]
        assert path.resolve().is_relative_to(report_path.parent.resolve())
        image=Image.open(path).convert('RGBA')
        arrays.append(np.asarray(image))
        bindings.append(dict(path=str(path),sha256=sha(path),size=list(image.size),rgba_sha256=hashlib.sha256(image.tobytes()).hexdigest()))
    return arrays,dict(receipt=str(receipt_path),receipt_sha256=sha(receipt_path),report_sha256=sha(report_path),images=bindings)

def differences(left,right):
    if left.shape!=right.shape:
        return dict(same_dimensions=False,changed_pixels=None)
    return dict(same_dimensions=True,changed_pixels=int(np.any(left!=right,axis=2).sum()))

def main():
    OUTPUT.mkdir()
    qualification_path=BASE/'storage-chart-candidate-only-qualification-1721-20261204.json'
    qualification=json.loads(qualification_path.read_bytes())
    assert len(qualification['controls'])==2
    actual,actual_binding=pair(ACTUAL)
    records=[]
    for record in qualification['controls']:
        path=Path(record['receipt'])
        assert sha(path)==record['receipt_sha256']
        arrays,binding=pair(path)
        binding['within_control']=differences(*arrays)
        binding['against_actual']=[dict(control_side=side,actual_side=target,**differences(array,reference)) for side,array in zip(('OR','SDR'),arrays) for target,reference in zip(('OR','SDR'),actual)]
        records.append(binding)
    proof=dict(status='decoded_candidate_only_control_pixels_measured',qualification_sha256=sha(qualification_path),actual=actual_binding,
        actual_difference=differences(*actual),controls=records,researcher_reviewed=False,exclusive_cause_proven=False,
        scope='Exact decoded pixels remove PNG/WebP container differences from this counterfactual. Equality or non-reproduction in two repetitions alone does not establish a universal renderer rule or dismiss an external-context effect.')
    (OUTPUT/'proof.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps({key:proof[key] for key in ('status','actual_difference')}))
    for record in records:
        print(json.dumps({key:record[key] for key in ('receipt','within_control','against_actual')}))

if __name__=='__main__':
    main()
