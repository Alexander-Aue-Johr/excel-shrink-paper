"""Independently decode every image pair of the three row34 native controls."""
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image

BASE = Path(__file__).parent
SOURCE = BASE/'row34-native-controls-qualification-1917-20261204.json'
OUT = BASE/'row34-control-independent-pixels-1921-20261204.json'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    assert not OUT.exists()
    proof=json.loads(SOURCE.read_bytes())
    records=[]
    for control in proof['records']:
        report_path=Path(control['report'])
        assert digest(report_path)==control['report_sha256']
        report=json.loads(report_path.read_bytes())
        pairs=[p for p in report['comparisons'] if (p['left'],p['right'])==('OR','SDR')]
        assert len(pairs)==1 and len(pairs[0]['findings'])==19
        for finding in pairs[0]['findings']:
            paths=[report_path.parent/finding[k] for k in ('left_png','right_png')]
            arrays=[np.array(Image.open(p).convert('RGBA')) for p in paths]
            a,b=arrays
            h,w=min(a.shape[0],b.shape[0]),min(a.shape[1],b.shape[1])
            changed=int(np.any(a[:h,:w]!=b[:h,:w],axis=2).sum())
            assert changed==0
            if control['variant']=='height_only':
                assert a.shape==(667,1170,4) and b.shape==(666,1170,4)
                colors,counts=np.unique(a[h:,:,:].reshape(-1,4),axis=0,return_counts=True)
                assert {tuple(c):int(n) for c,n in zip(colors,counts)}=={(255,255,153,255):1169,(255,255,255,255):1}
            else:
                assert a.shape==b.shape and a.shape[0]==667 and a.shape[2]==4
                assert np.array_equal(a,b)
            records.append(dict(variant=control['variant'],sheet=finding['sheet'],cell=finding['cell'],
                dimensions=[list(a.shape),list(b.shape)],changed_shared_rgba_pixels=changed,
                equal_rgba=bool(a.shape==b.shape and np.array_equal(a,b)),
                images=[dict(path=str(p),sha256=digest(p)) for p in paths]))
    assert len(records)==57
    result=dict(status='all57_row34_control_image_pairs_decoded',records=records,
                qualification_sha256=digest(SOURCE),equal_pairs=sum(r['equal_rgba'] for r in records),
                researcher_reviewed=False,scope='38 restored-padding pairs equal in full RGBA; 19 height-only pairs retain exactly one pale-yellow/white edge scanline. Restored controls capture A1:P35, whereas height-only and historical findings capture A1:S35. Equality is asserted only for each actual captured rectangle; native row34 heights are independently checked on all19 sheets. Private controls are not corpus coverage or producer admission.')
    OUT.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(dict(decoded_pairs=len(records),equal_pairs=result['equal_pairs'],sha256=digest(OUT))))


if __name__=='__main__':
    main()
