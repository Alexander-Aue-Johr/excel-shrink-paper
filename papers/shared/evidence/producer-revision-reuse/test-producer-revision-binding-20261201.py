"""Exercise revision gates with actual ZIP files and deliberate corruptions."""
import copy
import gzip
import hashlib
import json
import tempfile
import time
import zipfile
from pathlib import Path
from producer_revision_evidence import digest, record_digest, load_closed_audit, verify_current_files, verify_revision_binding

base = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
root = Path(tempfile.mkdtemp(prefix='producer-lineage-', dir='G:/deltasieve-work/post-icde2027'))
old = root / 'prior.xlsx'
new = root / 'current.xlsx'
with zipfile.ZipFile(old, 'w') as archive:
    archive.writestr('xl/worksheets/sheet1.xml', '<sheetData><c r="A1"><v>1</v></c></sheetData>')
new.write_bytes(old.read_bytes())
with zipfile.ZipFile(new, 'a') as archive:
    archive.comment = b'container-only change'
part_hash = hashlib.sha256(zipfile.ZipFile(old).read('xl/worksheets/sheet1.xml')).hexdigest()
audit = dict(name='fixture.xlsx', original_sha256=digest(old), prior_sha256=digest(old), new_sha256=digest(new),
             status='payload_identity_reuse_candidate', changed_parts=[],
             prior_part_hashes={'xl/worksheets/sheet1.xml':part_hash}, new_part_hashes={'xl/worksheets/sheet1.xml':part_hash})
source = root / 'closed-audit.jsonl.gz'
with gzip.open(source, 'wt') as stream:
    stream.write(json.dumps(audit)+'\n')
binding = dict(path=str(source), sha256=digest(source), count=1)
row = dict(corpus='fixture', name='fixture.xlsx', original=str(old), original_sha256=digest(old),
           prior_sheetshrink=str(old), prior_sheetshrink_sha256=digest(old), sheetshrink=str(new),sheetshrink_sha256=digest(new))
row['producer_revision_lineage'] = dict(corpus='fixture', name='fixture.xlsx',original_sha256=digest(old),
    prior_candidate=str(old), prior_candidate_sha256=digest(old), current_candidate=str(new),current_candidate_sha256=digest(new),
    changed_parts=[],zip_part_payloads_identical=True,exact_candidate_bytes_identical=False,audit_record_sha256=record_digest(audit))
verified = load_closed_audit(binding)['fixture.xlsx']
assert verify_revision_binding(row,verified) is True
verify_current_files(row)
cases = ['actual_container_only_positive']

def rejected(label, action):
    try:
        action()
    except ValueError:
        cases.append(label)
        return
    raise AssertionError('Expected rejection: '+label)

bad = copy.deepcopy(row)
bad['producer_revision_lineage']['zip_part_payloads_identical'] = False
rejected('contradictory_payload_flag',lambda:verify_revision_binding(bad,audit))
bad = copy.deepcopy(row)
bad['original_sha256'] = '0'*64
rejected('foreign_original',lambda:verify_revision_binding(bad,audit))
bad = copy.deepcopy(row)
bad['producer_revision_lineage']['audit_record_sha256'] = '0'*64
rejected('changed_audit_record',lambda:verify_revision_binding(bad,audit))
bad_audit = copy.deepcopy(audit)
bad_audit['changed_parts'] = ['xl/worksheets/sheet1.xml']
bad = copy.deepcopy(row)
bad['producer_revision_lineage']['audit_record_sha256'] = record_digest(bad_audit)
rejected('forged_changed_parts',lambda:verify_revision_binding(bad,bad_audit))
changed = copy.deepcopy(audit)
changed['new_part_hashes']['xl/worksheets/sheet1.xml'] = '1'*64
changed['changed_parts'] = ['xl/worksheets/sheet1.xml']
changed['status'] = 'changed_output_requires_qualification'
changed_row = copy.deepcopy(row)
changed_row['producer_revision_lineage'].update(zip_part_payloads_identical=False,changed_parts=changed['changed_parts'],audit_record_sha256=record_digest(changed))
assert verify_revision_binding(changed_row,changed) is False
cases.append('changed_payload_requires_native_repeat')
new.write_bytes(new.read_bytes()+b'tampered')
rejected('tampered_current_output',lambda:verify_current_files(row))
source.write_bytes(source.read_bytes()+b'tampered')
rejected('changed_closed_audit',lambda:load_closed_audit(binding))
proof = dict(created=time.time(),root=str(root),cases=cases,helper_sha256=digest(base/'producer_revision_evidence.py'))
(base/'producer-revision-binding-guard-proof-20261201.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(proof,indent=2))
