"""Bind independent untransformed chart controls to the observed finding images."""
from pathlib import Path
import hashlib,json,sys,time,zipfile
sys.path.insert(0,'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages')
from PIL import Image
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned');WORK=Path('G:/deltasieve-work/post-icde2027')
actual=WORK/'production-v52-worker1-batch0004-next146-20261201/case-004768'
receipt=json.loads((actual/'receipt.json').read_text());original=Path(receipt['original']);container=WORK/'case4768-container-only-original-20261201.xlsx'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pixels(p):
    with Image.open(p) as im:return hashlib.sha256(im.convert('RGBA').tobytes()).hexdigest()
with zipfile.ZipFile(original) as a,zipfile.ZipFile(container) as b:
    assert a.namelist()==b.namelist();assert a.comment!=b.comment
    members={n:hashlib.sha256(a.read(n)).hexdigest() for n in a.namelist()}
    assert members=={n:hashlib.sha256(b.read(n)).hexdigest() for n in b.namelist()}
def charts(root):
    report=root/'retained/report.json';d=json.loads(report.read_text());out={}
    for c in d['comparisons']:
        for f in c['charts']:
            out[f['chart']]={'left':pixels(report.parent/f['left_image']),'right':pixels(report.parent/f['right_image']),'pixels_differ':f['pixels_differ']}
    return out
observed=charts(actual);controls=[]
for index in [999778,999779]:
    root=WORK/f'case4768-original-container-repeat-control-20261201/case-{index:06d}'
    r=json.loads((root/'receipt.json').read_text());assert r['status']=='completed_with_findings'
    assert r['original_sha256']==sha(original) and r['sheetshrink_sha256']==sha(container)
    assert r['native']['returncode']==r['retention']['returncode']==0
    assert r['native']['job_counters']['active_processes']==r['retention']['job_counters']['active_processes']==0
    recorded=charts(root)
    matches={name:set([observed[name]['left'],observed[name]['right']]).issubset({recorded[name]['left'],recorded[name]['right']}) for name in observed if observed[name]['pixels_differ']}
    controls.append({'index':index,'charts':recorded,'both_actual_finding_pixel_variants_reproduced':matches,'receipt_sha256':sha(root/'receipt.json'),'report_sha256':sha(root/'retained/report.json')})
assert all(any(c['both_actual_finding_pixel_variants_reproduced'][name] for c in controls) for name,f in observed.items() if f['pixels_differ'])
proof={'observed':time.time(),'original_sha256':sha(original),'container_control_sha256':sha(container),'unchanged_zip_members':members,'actual_charts':observed,'controls':controls,'established':'Both pixel variants of each actual differing chart were independently observed with unchanged OOXML member payloads and no SheetShrink transformation. A producer change is not required to reproduce these particular image differences.','limits':'Does not establish the internal Excel cause or universal harmlessness of chart differences. No automatic suppression, no researcher-review label, no additional corpus coverage.','status':'Visual review required','researcher_reviewed':False}
(BASE/'case4768-untransformed-chart-reproduction-proof-20261201.json').write_text(json.dumps(proof,indent=2))
print(json.dumps({'controls':len(controls),'reproduced':[c['both_actual_finding_pixel_variants_reproduced'] for c in controls]}))
