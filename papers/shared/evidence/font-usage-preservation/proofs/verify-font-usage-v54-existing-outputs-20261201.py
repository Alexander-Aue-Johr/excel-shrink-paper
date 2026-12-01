"""Verify completed isolated outputs independently of ZIP entry ordering."""
from pathlib import Path
import gzip
import hashlib
import json
import time
import zipfile

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
ROOT = WORK / 'font-usage-v54-cdata-and-native-bridge-20261201'
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

manifest_path = BASE / 'runtime-original-font-usage-producer-v54-20261201.json'
manifest = json.loads(manifest_path.read_text())
assert digest(Path(manifest['runtime']) / 'sheetshrink.exe') == manifest['binary_sha256']
receipt = json.loads((ROOT / 'producer.receipt.json').read_text())
assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
assert receipt['command'][0] == str(Path(manifest['runtime']) / 'sheetshrink.exe')
report = json.loads((ROOT / 'batch-report.json').read_text())
assert report['summary']['processed'] == 11 and report['summary']['failed'] == 0
with gzip.open(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt') as stream:
    inventory = list(map(json.loads, stream))
records = []
for source in sorted((ROOT / 'input').glob('*.xlsx')):
    matches = [row for row in inventory if row['name'] == source.name]
    assert len(matches) == 1
    assert digest(source) == matches[0]['original_sha256']
    candidate = ROOT / 'optimized' / source.name
    preserved = []
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(candidate) as after:
        assert len(after.namelist()) == len(set(after.namelist()))
        for part in before.namelist():
            if part.startswith('xl/worksheets/') and part.endswith('.xml'):
                data = before.read(part)
                if b'<![CDATA[' in data:
                    assert after.read(part) == data
                    preserved.append(part)
    records.append({'name': source.name, 'source_sha256': digest(source),
                    'candidate_sha256': digest(candidate), 'unchanged_cdata_parts': preserved})
assert len(records) == 11 and sum(bool(row['unchanged_cdata_parts']) for row in records) == 8
controls = [
    ('datagov', 'PFAS Universe Supplemental A Data_final_e0b539a99ca4.xlsx', WORK / 'pfas-actual-font-usage-producer-v53-20261201/optimized'),
    ('enron', 'f12f0da65c6ebc94d62c92a5761c70b0f0f5788a86753e4a0eec230a420b35fc.xlsx', WORK / 'font-usage-v53-confirmed-regression-producer-20261201/optimized'),
    ('destatis', 'statistischer-bericht-pruefungen-2110420237005.xlsx', WORK / 'font-usage-v53-confirmed-regression-producer-20261201/optimized'),
]
bridges = []
for corpus, name, prior_root in controls:
    prior, current = prior_root / name, ROOT / 'optimized' / name
    with zipfile.ZipFile(prior) as before, zipfile.ZipFile(current) as after:
        assert len(before.namelist()) == len(set(before.namelist()))
        assert len(after.namelist()) == len(set(after.namelist()))
        assert sorted(before.namelist()) == sorted(after.namelist()), name
        assert before.comment == after.comment
        assert all(before.read(part) == after.read(part) for part in before.namelist()), name
        reordered = before.namelist() != after.namelist()
    bridges.append({'corpus': corpus, 'name': name, 'prior_sha256': digest(prior),
                    'current_sha256': digest(current), 'all_zip_payloads_equal': True,
                    'zip_entry_order_changed': reordered})
proof = {'finished': time.time(), 'producer_binary_sha256': manifest['binary_sha256'],
         'producer_manifest_sha256': digest(manifest_path), 'summary': report['summary'],
         'cdata_part_checks': records, 'native_control_payload_bridges': bridges,
         'scope': 'Isolated outputs; exact OOXML payload bridges only, not byte-identical containers. No active inventory replaced. CDATA cases require cell/native follow-up.'}
(BASE / 'font-usage-v54-cdata-and-native-bridge-proof-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof, indent=2))
