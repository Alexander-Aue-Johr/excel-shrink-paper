"""Bind producer revisions to closed ZIP audits without relabelling native evidence."""
import gzip
import hashlib
import json
from pathlib import Path


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def record_digest(record):
    payload = json.dumps(record, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(payload).hexdigest()


def load_closed_audit(binding):
    path = Path(binding['path'])
    if digest(path) != binding['sha256']:
        raise ValueError('Closed producer audit changed')
    records = {}
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        for record in map(json.loads, stream):
            if record['name'] in records:
                raise ValueError('Duplicate workbook in producer audit')
            records[record['name']] = record
    if len(records) != binding['count']:
        raise ValueError('Closed producer audit count differs')
    return records


def verify_revision_binding(row, audit):
    lineage = row['producer_revision_lineage']
    expected = (
        row['corpus'], row['name'], row['original_sha256'],
        row['prior_sheetshrink_sha256'], row['sheetshrink_sha256'],
    )
    actual = (
        lineage['corpus'], lineage['name'], lineage['original_sha256'],
        lineage['prior_candidate_sha256'], lineage['current_candidate_sha256'],
    )
    if actual != expected:
        raise ValueError('Producer lineage does not bind this cohort row')
    if (str(Path(lineage['prior_candidate'])) != str(Path(row['prior_sheetshrink']))
            or str(Path(lineage['current_candidate'])) != str(Path(row['sheetshrink']))):
        raise ValueError('Producer lineage paths differ from the cohort')
    if (audit['name'], audit['original_sha256'], audit['prior_sha256'], audit['new_sha256']) != (
            row['name'], row['original_sha256'], row['prior_sheetshrink_sha256'], row['sheetshrink_sha256']):
        raise ValueError('Closed audit refers to different input bytes')
    if record_digest(audit) != lineage['audit_record_sha256']:
        raise ValueError('Closed audit record changed')
    before, after = audit['prior_part_hashes'], audit['new_part_hashes']
    changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    payloads_identical = before == after
    if (audit['changed_parts'] != changed or lineage['changed_parts'] != changed
            or lineage['zip_part_payloads_identical'] != payloads_identical
            or (audit['status'] == 'payload_identity_reuse_candidate') != payloads_identical):
        raise ValueError('Producer payload classification contradicts its ZIP maps')
    if lineage['exact_candidate_bytes_identical'] != (audit['prior_sha256'] == audit['new_sha256']):
        raise ValueError('Whole-file and payload identity were confused')
    return payloads_identical


def verify_current_files(row):
    for key, hash_key in [
        ('original', 'original_sha256'),
        ('prior_sheetshrink', 'prior_sheetshrink_sha256'),
        ('sheetshrink', 'sheetshrink_sha256'),
    ]:
        if digest(row[key]) != row[hash_key]:
            raise ValueError('Current producer input/output differs from its closed audit: ' + key)
