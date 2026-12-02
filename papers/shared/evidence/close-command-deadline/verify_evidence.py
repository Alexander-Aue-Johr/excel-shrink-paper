"""Check archived bytes and recorded close controls without running Excel."""
import gzip
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).parent
manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
for name, identity in manifest['files'].items():
    p = (ROOT / name).resolve()
    assert p.is_relative_to(ROOT.resolve())
    data = p.read_bytes()
    assert len(data) == identity['bytes']
    assert hashlib.sha256(data).hexdigest() == identity['sha256']
def read(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))
proof = read('native-qualification.json')
assert proof['status'] == 'qualified_close_deadline'
for control in proof['controls']:
    assert control['native']['job_counters']['active_processes'] == 0
    if control['label'] == 'old-delayed-close':
        assert control['native']['returncode'] != 0
        assert '15 seconds' in control['expected_failure']['error']
        continue
    assert control['native']['returncode'] == 0
    assert control['retention']['returncode'] == 0
    assert control['retention']['job_counters']['active_processes'] == 0
    name = control['label']
    raw = gzip.decompress((ROOT / (name + '-report.json.gz')).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == control['report_sha256']
    report = json.loads(raw)
    expected = 0 if name == 'new-delayed-close' else 1
    assert report['portable_report']['different_regions'] == expected
    if name == 'new-delayed-close':
        assert control['delayed_close_timing']['elapsed_ms'] >= 16000
    bundle = json.loads(gzip.decompress((ROOT / (name + '-bundle.json.gz')).read_bytes()))
    for relative, image in bundle['images'].items():
        data = (ROOT / 'images' / Path(relative).name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == image['sha256']
for label in ('baseline', 'fixed'):
    record = read(label + '-transport.json')
    raw = gzip.decompress((ROOT / (label + '-tests.log.gz')).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == record['log_sha256']
    assert record['job_counters']['active_processes'] == 0
print('PASS: archived hashes, native deadline counterfactual, retained pixel negative control and transport receipts.')
