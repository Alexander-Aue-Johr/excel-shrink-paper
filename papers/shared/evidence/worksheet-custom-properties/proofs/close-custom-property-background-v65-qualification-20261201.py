"""Close qualification provenance, retaining non-admitted control attempts."""
import gzip
import hashlib
import json
import time
from pathlib import Path

BASE = Path(r'J:\deltasieve-work\post-icde2027\paper-aligned')
WORK = Path(r'G:\deltasieve-work\post-icde2027')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


source = BASE / 'custom-property-background-v65-native-qualification-proof-20261201.json'
proof = json.loads(source.read_text())
extra = []
for root_name, index, disposition in [
    ('custom-property-background-v65-native-20261201', 993003, 'unbounded_global_paint_control_rejected_not_validated'),
    ('custom-property-background-v65-finite-paint-native-20261201', 993004, 'post_save_difference_not_retained_excluded_from_negative_admission'),
]:
    case = WORK / root_name / f'case-{index:06d}'
    receipt_path = case / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    assert receipt['native']['job_counters']['active_processes'] == 0
    assert proof['binary_sha256'] in receipt['binary_hashes'].values()
    assert digest(receipt['original']) == receipt['original_sha256']
    assert digest(receipt['sheetshrink']) == receipt['sheetshrink_sha256']
    record = {
        'index': index, 'receipt': str(receipt_path), 'receipt_sha256': digest(receipt_path),
        'status': receipt['status'], 'disposition': disposition,
        'native_job_counters': receipt['native']['job_counters'],
        'elapsed_seconds': receipt['finished'] - receipt['started'],
    }
    if index == 993003:
        assert receipt['native']['returncode'] == 1
        assert receipt['failure']['kind'] == 'unbounded_capture_plan'
        record['failure'] = receipt['failure']
    else:
        assert receipt['native']['returncode'] == 0
        report_path = case / 'retained/report.json'
        report = json.loads(report_path.read_text())
        assert report['candidate_count'] == 0
        contexts = []
        for transition_index in [0, 2]:
            transition = report['transitions'][transition_index]
            with gzip.open(report_path.parent / transition['changes_file'], 'rt') as stream:
                contexts.append(json.loads(next(stream))['contexts'][1])
        assert contexts[0] == contexts[1]
        record.update(report_sha256=digest(report_path), candidate_count=0,
                      saved_style_contexts=contexts, paired_pixel_observations=0)
    extra.append(record)
proof.update(qualification_closed=time.time(), initial_qualification_proof_sha256=digest(source),
             additional_control_attempts=extra,
             independent_verifier_sha256=digest(BASE / 'verify-custom-property-background-v65-native-20261201.py'))
output = BASE / 'custom-property-background-v65-native-qualification-proof-20261201-r2.json'
assert not output.exists()
output.write_text(json.dumps(proof, indent=2))
print(json.dumps({'proof': str(output), 'sha256': digest(output), 'complete_controls': len(proof['records']),
                  'other_attempts_retained': len(extra)}))
