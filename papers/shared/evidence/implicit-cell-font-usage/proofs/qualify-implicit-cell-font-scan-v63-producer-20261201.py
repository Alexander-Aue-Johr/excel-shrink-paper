"""Exercise sparse format-source tails without replacing active corpus inputs."""
from pathlib import Path
import collections
import gzip
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time
import zipfile

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
spec = importlib.util.spec_from_file_location('bounded', BASE / 'run-pfas-resave-before-shrink-20261201.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
manifest_path = BASE / 'runtime-implicit-cell-font-scan-producer-v63-20261201.json'
if not manifest_path.exists():
    owners = []
    for process in m.psutil.process_iter(['name', 'cmdline']):
        try:
            if process.info['name'].lower().startswith('python') and any(
                Path(arg).name == 'build-implicit-cell-font-scan-producer-v63-20261201.py'
                for arg in process.info['cmdline'] or []
            ):
                owners.append((process.pid, process.create_time()))
        except (m.psutil.NoSuchProcess, m.psutil.AccessDenied):
            pass
    assert len(owners) == 1
    pid, birth = owners[0]
    while not manifest_path.exists():
        owner = m.psutil.Process(pid)
        assert abs(owner.create_time() - birth) < .01
        assert any(Path(arg).name == 'build-implicit-cell-font-scan-producer-v63-20261201.py' for arg in owner.cmdline())
        time.sleep(5)
manifest = json.loads(manifest_path.read_text())
binary = Path(manifest['runtime']) / 'sheetshrink.exe'
assert m.native.digest(binary) == manifest['binary_sha256']
with gzip.open(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt') as stream:
    inventory = list(map(json.loads, stream))
previous = WORK / 'font-usage-v54-cdata-and-native-bridge-20261201'
names = [path.name for path in (previous / 'input').glob('*.xlsx')]
kultur = 'kulturfinanzbericht-gesamtmaterial-1023003229005.xlsx'
names.append(kultur)
selected = []
for name in names:
    matches = [row for row in inventory if row['name'] == name]
    assert len(matches) == 1
    selected.append(matches[0])
m.ROOT = WORK / 'implicit-cell-font-scan-v63-preservation-qualification-20261201'
assert not m.ROOT.exists()
(m.ROOT / 'input').mkdir(parents=True)
(m.ROOT / 'temp').mkdir()
for row in selected:
    source = Path(row['original'])
    assert m.native.digest(source) == row['original_sha256']
    shutil.copyfile(source, m.ROOT / 'input' / row['name'])
m.run_bounded([
    str(binary), 'shrink', str(m.ROOT / 'input'), str(m.ROOT / 'optimized'),
    '--rayon-threads', '16', '--writer-workers', '2', '--max-active-workbooks', '1',
    '--parallel-range-chunk-size', '16777216', '--largest-first',
    '--batch-report', str(m.ROOT / 'batch-report.json'),
], m.ROOT / 'producer.log')
report = json.loads((m.ROOT / 'batch-report.json').read_text())
assert report['summary']['processed'] == 12 and report['summary']['failed'] == 0
records = []
for row in selected:
    source = m.ROOT / 'input' / row['name']
    candidate = m.ROOT / 'optimized' / row['name']
    assert m.native.digest(source) == row['original_sha256']
    preserved = []
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(candidate) as after:
        assert len(after.namelist()) == len(set(after.namelist()))
        assert before.read('xl/styles.xml') == after.read('xl/styles.xml')
        for part in before.namelist():
            if part.startswith('xl/worksheets/') and part.endswith('.xml'):
                data = before.read(part)
                if b'<![CDATA[' in data:
                    assert after.read(part) == data
                    preserved.append(part)
    records.append({'name': row['name'], 'source_sha256': row['original_sha256'],
                    'candidate_sha256': m.native.digest(candidate),
                    'candidate_bytes': candidate.stat().st_size, 'unchanged_cdata_parts': preserved})
with zipfile.ZipFile(m.ROOT / 'optimized' / kultur) as archive:
    sheet = archive.read('xl/worksheets/sheet12.xml')
    assert b'<c r="N99" s="215"/>' in sheet
    assert b'<c r="B78" s="309"/>' in sheet
    census = {'sheet12_cells': len(re.findall(rb'<c(?:\s|>)', sheet)),
              'sheet12_rows': len(re.findall(rb'<row(?:\s|>)', sheet)), 'sheet12_bytes': len(sheet)}
    assert census['sheet12_cells'] < 3000, census
proof = {'finished': time.time(), 'producer_binary_sha256': manifest['binary_sha256'],
         'producer_manifest_sha256': m.native.digest(manifest_path), 'summary': report['summary'],
         'controls': records, 'kulturfinanzbericht': census,
         'scope': 'Isolated actual outputs; no corpus admission. Cell audit and native controls follow.'}
(BASE / 'implicit-cell-font-scan-v63-preservation-qualification-proof-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof), flush=True)

pairs = [{'label': row['name'], 'left': str(m.ROOT / 'input' / row['name']),
          'right': str(m.ROOT / 'optimized' / row['name'])} for row in selected]
audit_manifest = m.ROOT / 'cell-audit-pairs.json'
audit_manifest.write_text(json.dumps(pairs, indent=2))
m.run_bounded(['D:/DSV2/runtime-single-visible-window-v52-20261201/deltasieve.exe',
               'regression', 'cell-audit', '--manifest', str(audit_manifest),
               '--output', str(m.ROOT / 'cell-audit')], m.ROOT / 'cell-audit.log')
audit = json.loads((m.ROOT / 'cell-audit/summary.json').read_text())
assert audit['total'] == 12 and all(row['status'] == 'equal_cell_contents' and row['difference_records'] == 0 for row in audit['pairs'])
for row in selected:
    assert m.native.digest(m.ROOT / 'input' / row['name']) == row['original_sha256']


# The font-scan extension must preserve the prior producer's actual part payloads.
prior_root = WORK / 'font-usage-v55-producer-qualification-20261201' / 'optimized'
comparisons = []
for row in selected:
    old = prior_root / row['name']
    new = m.ROOT / 'optimized' / row['name']
    with zipfile.ZipFile(old) as left, zipfile.ZipFile(new) as right:
        assert len(left.namelist()) == len(set(left.namelist()))
        assert set(left.namelist()) == set(right.namelist())
        changed = [name for name in left.namelist() if left.read(name) != right.read(name)]
        assert not changed, (row['name'], changed)
    comparisons.append(dict(name=row['name'], prior_sha256=m.native.digest(old),
                            candidate_sha256=m.native.digest(new), all_zip_part_payloads_identical=True))
proof.update(prior_producer_comparisons=comparisons,
             cell_audit_summary_sha256=m.native.digest(m.ROOT / 'cell-audit/summary.json'),
             scope='Twelve preservation controls retain every prior v55 ZIP part payload and have zero original/output cell differences. This is not a new native comparison or whole-corpus equivalence claim.')
(BASE / 'implicit-cell-font-scan-v63-preservation-qualification-proof-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof), flush=True)
subprocess.run([sys.executable, str(BASE / 'run-implicit-cell-font-scan-real-controls-20261201.py'), '--version', '63'], check=True)
