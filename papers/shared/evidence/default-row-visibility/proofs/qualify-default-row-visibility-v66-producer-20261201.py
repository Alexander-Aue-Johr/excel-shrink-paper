"""Generate and audit isolated real producer outputs before any corpus admission."""
import gzip
import hashlib
import importlib.util
import json
import shutil
import time
import zipfile
from pathlib import Path
import psutil

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
MANIFEST = BASE/'runtime-default-row-visibility-producer-v66-20261201.json'
BUILD_SCRIPT = 'build-default-row-visibility-producer-v66-20261201.py'
if not MANIFEST.exists():
    owners = []
    for process in psutil.process_iter(['name','cmdline']):
        if process.info['name'].lower().startswith('python') and any(
            Path(arg).name == BUILD_SCRIPT for arg in process.info['cmdline'] or []):
            owners.append((process.pid,process.create_time()))
    assert len(owners) == 1
    pid,birth = owners[0]
    while not MANIFEST.exists():
        owner = psutil.Process(pid)
        assert abs(owner.create_time()-birth)<0.01
        time.sleep(2)

spec = importlib.util.spec_from_file_location('bounded',BASE/'run-pfas-resave-before-shrink-20261201.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
manifest = json.loads(MANIFEST.read_text())
binary = Path(manifest['runtime'])/'sheetshrink.exe'
assert m.native.digest(binary)==manifest['binary_sha256']
with gzip.open(BASE/'all-corpus-validation-inventory-font-preservation-v64-staged-20261201.jsonl.gz','rt') as stream:
    inventory = list(map(json.loads,stream))
receipt = json.loads((WORK/'production-v61-worker1-batch0002-next200-20261201/case-009014/receipt.json').read_text())
names = [receipt['name'],
         'f12f0da65c6ebc94d62c92a5761c70b0f0f5788a86753e4a0eec230a420b35fc.xlsx',
         'statistischer-bericht-pruefungen-2110420237005.xlsx']
selected = []
for name in names:
    matches = [row for row in inventory if row['name']==name]
    assert len(matches)==1
    selected.append(matches[0])
m.ROOT = WORK/'default-row-visibility-v66-producer-qualification-20261201'
assert not m.ROOT.exists()
(m.ROOT/'input').mkdir(parents=True)
(m.ROOT/'temp').mkdir()
for row in selected:
    assert m.native.digest(row['original'])==row['original_sha256']
    shutil.copyfile(row['original'],m.ROOT/'input'/row['name'])
m.run_bounded([str(binary),'shrink',str(m.ROOT/'input'),str(m.ROOT/'optimized'),
               '--rayon-threads','2','--writer-workers','2','--max-active-workbooks','1',
               '--parallel-range-chunk-size','16777216','--largest-first',
               '--batch-report',str(m.ROOT/'batch-report.json')],m.ROOT/'producer.log')
report = json.loads((m.ROOT/'batch-report.json').read_text())
assert report['summary']['processed']==3 and report['summary']['failed']==0
records = []
for row in selected:
    candidate = m.ROOT/'optimized'/row['name']
    with zipfile.ZipFile(row['sheetshrink']) as old,zipfile.ZipFile(candidate) as new:
        assert set(old.namelist())==set(new.namelist())
        changed = [part for part in old.namelist() if old.read(part)!=new.read(part)]
        assert all(part.startswith('xl/worksheets/') and part.endswith('.xml') for part in changed)
        if row['name']==receipt['name']:
            assert b'<row r="176"' in new.read('xl/worksheets/sheet13.xml')
    records.append({'corpus':row['corpus'],'name':row['name'],'original':row['original'],
                    'original_sha256':row['original_sha256'],'prior_candidate':row['sheetshrink'],
                    'prior_candidate_sha256':row['sheetshrink_sha256'],'candidate':str(candidate),
                    'candidate_sha256':m.native.digest(candidate),'changed_parts':changed})
proof = {'at':time.time(),'producer_binary_sha256':manifest['binary_sha256'],
         'producer_manifest_sha256':m.native.digest(MANIFEST),'summary':report['summary'],
         'outputs':records,'scope':'Isolated actual outputs; no corpus admission. Native qualification remains pending.'}
(BASE/'default-row-visibility-v66-actual-output-proof-20261201.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(proof),flush=True)
pairs = [{'label':r['name'],'left':r['prior_candidate'],'right':r['candidate']} for r in records]
pair_path=m.ROOT/'prior-producer-cell-audit-pairs.json'
pair_path.write_text(json.dumps(pairs,indent=2))
m.run_bounded(['D:/DSV2/runtime-single-visible-window-v52-20261201/deltasieve.exe','regression','cell-audit',
               '--manifest',str(pair_path),'--output',str(m.ROOT/'prior-producer-cell-audit')],m.ROOT/'cell-audit.log')
audit=json.loads((m.ROOT/'prior-producer-cell-audit/summary.json').read_text())
assert audit['total']==3
assert all(row['status']=='equal_cell_contents' and row['difference_records']==0 for row in audit['pairs'])
proof.update(cell_contents_equal_to_prior_producer=True,cell_audit_summary_sha256=m.native.digest(m.ROOT/'prior-producer-cell-audit/summary.json'))
(BASE/'default-row-visibility-v66-actual-output-proof-20261201.json').write_text(json.dumps(proof,indent=2))
