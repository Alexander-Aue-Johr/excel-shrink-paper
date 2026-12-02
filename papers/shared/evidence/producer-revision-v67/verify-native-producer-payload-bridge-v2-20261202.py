"""Verify a direct payload bridge from observed native inputs to a newer producer.

Earlier intermediate reuse certificates are not treated as new observations.
The actual native candidate and the new candidate must have identical ZIP maps.
"""
import hashlib
import json
import zipfile
from pathlib import Path

from producer_revision_evidence import digest, record_digest


def zip_payload_hashes(path):
    result = {}
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            if member.filename in result:
                raise ValueError('Duplicate ZIP member in producer candidate')
            with archive.open(member) as stream:
                result[member.filename] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return result


def verify_observed_payload_bridge(record, audit, current_candidate, *, expected_audit_record_sha256):
    """Return byte evidence only; native-method and bundle admission stay separate."""
    if record_digest(audit) != expected_audit_record_sha256:
        raise ValueError('Closed audit record differs from the frozen producer lineage')
    receipt_path = Path(record['receipt'])
    if digest(receipt_path) != record['receipt_sha256']:
        raise ValueError('Observed native receipt changed')
    receipt = json.loads(receipt_path.read_text())
    expected = (audit['corpus'], audit['name'], audit['original_sha256'])
    if (record['corpus'], record['name'], record['original_sha256']) != expected:
        raise ValueError('Native observation belongs to another original')
    if (receipt['corpus'], receipt['name'], receipt['original_sha256']) != expected:
        raise ValueError('Native receipt belongs to another original')
    observed_sha = record['candidate_sha256']
    if receipt['sheetshrink_sha256'] != observed_sha:
        raise ValueError('Native receipt and observation candidates differ')
    observed_path = Path(receipt['sheetshrink'])
    if digest(observed_path) != observed_sha:
        raise ValueError('Actual observed candidate bytes changed')
    if digest(receipt['original']) != audit['original_sha256']:
        raise ValueError('Actual observed original bytes changed')
    if digest(current_candidate) != audit['new_sha256']:
        raise ValueError('Current producer candidate bytes changed')
    # A freshly verified whole-archive identity binds every uncompressed ZIP
    # payload to its already closed audit map. Re-inflating the identical bytes
    # adds no evidence. Older, independently observed archives still need their
    # own direct ZIP scan; no intermediate reuse certificate is substituted.
    current_parts = audit['new_part_hashes']
    if observed_sha == audit['prior_sha256']:
        observed_parts = audit['prior_part_hashes']
        observed_map_source = 'fresh_archive_identity_to_closed_prior_audit_map'
    elif observed_sha == audit['new_sha256']:
        observed_parts = audit['new_part_hashes']
        observed_map_source = 'fresh_archive_identity_to_closed_current_audit_map'
    else:
        observed_parts = zip_payload_hashes(observed_path)
        observed_map_source = 'fresh_direct_observed_zip_payload_scan' 
    if observed_parts != current_parts:
        raise ValueError('Actual observed candidate payloads differ from current output')
    return {
        'status': 'actual_observed_and_current_candidate_payloads_identical',
        'original_sha256': audit['original_sha256'],
        'observed_candidate': str(observed_path),
        'observed_candidate_sha256': observed_sha,
        'prior_revision_candidate_sha256': audit['prior_sha256'],
        'current_candidate': str(current_candidate),
        'current_candidate_sha256': audit['new_sha256'],
        'closed_audit_record_sha256': record_digest(audit),
        'zip_payload_map_sha256': record_digest(current_parts),
        'zip_parts': len(current_parts),
        'observed_map_source': observed_map_source,
        'current_map_source': 'fresh_archive_identity_to_closed_current_audit_map',
        'receipt_sha256': record['receipt_sha256'],
        'new_native_execution_performed': False,
        'scope': 'Direct input byte evidence only. Native method, complete job exit, '
                 'bundle integrity and worksheet coverage require independent admission.',
    }
