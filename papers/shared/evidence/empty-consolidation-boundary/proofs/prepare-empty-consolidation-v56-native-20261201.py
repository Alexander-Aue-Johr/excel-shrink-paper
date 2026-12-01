"""Prepare matched baseline inputs and one explicit visible-negative control."""
from pathlib import Path
import gzip
import hashlib
import json
import re
import zipfile

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
NAME = 'empty-consolidation-v56-native-20261201'
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

manifest_path = BASE / 'runtime-empty-consolidation-v56-20261201.json'
manifest = json.loads(manifest_path.read_text())
assert manifest['capture_policy'] == 'targeted-content-grid-v56'
assert digest(Path(manifest['runtime']) / 'deltasieve.exe') == manifest['binary_sha256']
with gzip.open(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt') as stream:
    matches = [row for row in map(json.loads, stream) if row['name'] == 'Congress Run Taxa Data Final_81a3feb23ce5.xlsx']
assert len(matches) == 1
row = matches[0]
baseline = json.loads((BASE / 'case5349-v52-complete-baseline-proof-20261201.json').read_text())
assert baseline['source_sha256'] == row['original_sha256']
assert baseline['candidate_sha256'] == row['sheetshrink_sha256']
negative_root = WORK / 'empty-consolidation-v56-negative-input-20261201'
negative_root.mkdir(exist_ok=True)
negative = negative_root / 'Congress Run Taxa Data Final-negative-H2.xlsx'
assert not negative.exists()
source = Path(row['sheetshrink'])
assert digest(source) == row['sheetshrink_sha256']
with zipfile.ZipFile(source) as before, zipfile.ZipFile(negative, 'w') as after:
    after.comment = before.comment
    for info in before.infolist():
        data = before.read(info.filename)
        if info.filename == 'xl/worksheets/sheet1.xml':
            found = list(re.finditer(rb'<c r="H2"([^>]*)>.*?</c>', data, re.S))
            assert len(found) == 1
            cell = found[0]
            opening = re.sub(rb'\s+t="[^"]*"', b'', cell[0].split(b'>', 1)[0])
            replacement = opening + b' t="inlineStr"><is><t>NEGATIVE</t></is></c>'
            data = data[:cell.start()] + replacement + data[cell.end():]
        after.writestr(info, data)
with zipfile.ZipFile(source) as before, zipfile.ZipFile(negative) as after:
    changed = [part for part in before.namelist() if before.read(part) != after.read(part)]
    assert changed == ['xl/worksheets/sheet1.xml']
assert digest(source) == row['sheetshrink_sha256']
(negative_root / 'negative-H2-proof.json').write_text(json.dumps({
    'source_candidate_sha256': row['sheetshrink_sha256'], 'negative_sha256': digest(negative),
    'changed_parts': changed, 'cell': 'H2', 'new_inline_text': 'NEGATIVE',
    'scope': 'Deliberate visible negative control; source inputs unchanged. Earlier failed A2 preparation is not used.'
}, indent=2))
rows = [
    {**row, 'queue_index': 996001, 'diagnostic_scope': 'Exact same inputs as completed2066s/2567region v52 baseline; isolatedv56 validator control.'},
    {**row, 'queue_index': 996002, 'sheetshrink': str(negative),
     'sheetshrink_sha256': digest(negative), 'diagnostic_scope': 'Deliberate visible H2 text replacement; expected pixel finding. Not producer regression.'},
]
queue = BASE / (NAME + '-queue.jsonl.gz')
assert not queue.exists()
with gzip.open(queue, 'wt') as stream:
    for entry in rows:
        stream.write(json.dumps(entry) + '\n')
source_name = 'pfas-restored-font-anchor-native-control-20261201'
summary = json.loads((BASE / (source_name + '-summary.json')).read_text())
summary.update(total=2, queue_sha256=digest(queue),
               shared_profile_pool=str(WORK / 'empty-consolidation-v56-native-profiles-20261201'),
               corpora={'datagov': 2}, scope='Isolated background qualification positive+visible-negative controls; no active cohort replacement.',
               runtime_manifest_sha256=digest(manifest_path), runtime_binary_sha256=manifest['binary_sha256'])
(BASE / (NAME + '-summary.json')).write_text(json.dumps(summary, indent=2))
script = BASE / ('run-' + NAME + '.py')
assert not script.exists()
text = (BASE / ('run-' + source_name + '.py')).read_text().replace(source_name, NAME)
text = text.replace('runtime-single-visible-window-v52-20261201', 'runtime-empty-consolidation-v56-20261201')
text = text.replace("'qualified_for_local_production'", "'isolated_empty_consolidation_native_qualification_pending'")
script.write_text(text)
print('Prepared exact baseline and single-cell H2 negative control', flush=True)
