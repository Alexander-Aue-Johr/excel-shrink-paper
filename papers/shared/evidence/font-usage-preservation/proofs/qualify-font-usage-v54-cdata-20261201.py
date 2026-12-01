"""Retry actual CDATA failures and bridge unchanged native-qualified controls."""
from pathlib import Path
import gzip
import importlib.util
import json
import re
import shutil
import time
import zipfile

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
spec = importlib.util.spec_from_file_location('bounded', BASE / 'run-pfas-resave-before-shrink-20261201.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
manifest_path = BASE / 'runtime-original-font-usage-producer-v54-20261201.json'
if not manifest_path.exists():
    owners = []
    for process in m.psutil.process_iter(['name', 'cmdline']):
        try:
            if process.info['name'].lower().startswith('python') and any(
                Path(arg).name == 'build-original-font-usage-producer-v54-20261201.py'
                for arg in process.info['cmdline'] or []
            ):
                owners.append((process.pid, process.create_time()))
        except (m.psutil.NoSuchProcess, m.psutil.AccessDenied):
            pass
    assert len(owners) == 1, 'Expected exactly one identified build owner'
    pid, birth = owners[0]
    while not manifest_path.exists():
        current = m.psutil.Process(pid)
        assert abs(current.create_time() - birth) < .01
        assert any(Path(arg).name == 'build-original-font-usage-producer-v54-20261201.py' for arg in current.cmdline())
        time.sleep(5)

manifest = json.loads(manifest_path.read_text())
binary = Path(manifest['runtime']) / 'sheetshrink.exe'
assert m.native.digest(binary) == manifest['binary_sha256']
snapshot = json.loads((BASE / 'producer-v54-corpus-profile-prebuild-snapshot-20261201.json').read_text())
repo = Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
assert snapshot['release_log_absent']
for part, expected in snapshot['inputs'].items():
    assert m.native.digest(repo / part) == expected

log = (WORK / 'all-corpus-font-usage-v53-shadow-20261201/destatis/producer.log').read_text(errors='replace')
failed_names = sorted(set(re.findall(r'original_font_usage_failed.*?originals\\([^\r\n]+?\.xlsx) error=', log)))
assert len(failed_names) == 8
with gzip.open(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt') as stream:
    inventory = [json.loads(line) for line in stream]
controls = [
    ('datagov', 'PFAS Universe Supplemental A Data_final_e0b539a99ca4.xlsx', WORK / 'pfas-actual-font-usage-producer-v53-20261201/optimized'),
    ('enron', 'f12f0da65c6ebc94d62c92a5761c70b0f0f5788a86753e4a0eec230a420b35fc.xlsx', WORK / 'font-usage-v53-confirmed-regression-producer-20261201/optimized'),
    ('destatis', 'statistischer-bericht-pruefungen-2110420237005.xlsx', WORK / 'font-usage-v53-confirmed-regression-producer-20261201/optimized'),
]
requested = [('destatis', name) for name in failed_names] + [(corpus, name) for corpus, name, _ in controls]
selected = []
for corpus, name in requested:
    matches = [row for row in inventory if row['corpus'] == corpus and row['name'] == name]
    assert len(matches) == 1, (corpus, name)
    selected.append(matches[0])
m.ROOT = WORK / 'font-usage-v54-cdata-and-native-bridge-20261201'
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
assert report['summary']['failed'] == 0 and report['summary']['processed'] == 11
records = []
for row in selected:
    source = m.ROOT / 'input' / row['name']
    candidate = m.ROOT / 'optimized' / row['name']
    assert m.native.digest(source) == row['original_sha256']
    preserved = []
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(candidate) as output:
        for part in original.namelist():
            if part.startswith('xl/worksheets/') and part.endswith('.xml'):
                data = original.read(part)
                if b'<![CDATA[' in data:
                    assert output.read(part) == data, (row['name'], part)
                    preserved.append(part)
    if row['name'] in failed_names:
        assert preserved, row['name']
    records.append({'name': row['name'], 'source_sha256': row['original_sha256'],
                    'candidate_sha256': m.native.digest(candidate), 'unchanged_cdata_parts': preserved})
bridges = []
for corpus, name, prior_root in controls:
    prior, current = prior_root / name, m.ROOT / 'optimized' / name
    with zipfile.ZipFile(prior) as before, zipfile.ZipFile(current) as after:
        assert len(before.namelist()) == len(set(before.namelist())), name
        assert len(after.namelist()) == len(set(after.namelist())), name
        assert sorted(before.namelist()) == sorted(after.namelist()), name
        assert before.comment == after.comment
        assert all(before.read(part) == after.read(part) for part in before.namelist()), name
    bridges.append({'corpus': corpus, 'name': name, 'prior_sha256': m.native.digest(prior),
                    'current_sha256': m.native.digest(current), 'all_zip_payloads_equal': True})
proof = {'finished': time.time(), 'producer_binary_sha256': manifest['binary_sha256'],
         'producer_manifest_sha256': m.native.digest(manifest_path), 'summary': report['summary'],
         'cdata_part_checks': records, 'native_control_payload_bridges': bridges,
         'scope': 'Isolated producer qualification. Unchanged payloads bridge prior native controls; CDATA retries still require cell audits and appropriate native validation. No active inventory replaced.'}
(BASE / 'font-usage-v54-cdata-and-native-bridge-proof-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof), flush=True)
