"""Bind Pivot metadata to independent stage snapshots and unchanged native source files."""
import json
from pathlib import Path
import re

from duplicate_sheet_id_evidence_v2 import verify_sheet_id_sources


def expected_pivot_preparations(audit_path):
    audit = json.loads(Path(audit_path).read_bytes())
    if audit['status'] != 'all_private_package_footprints_verified':
        raise ValueError('Private preparation audit is incomplete')
    expected = {}
    for row in audit['records']:
        if row.get('source_unchanged') is not True or row['source_sha256'] in expected:
            raise ValueError('Source identity is not independently preserved and unique')
        pivot = row['pivot_stage']
        raw = pivot['preparation']
        def snake(key):
            return re.sub(r'(?<!^)(?=[A-Z])', '_', key).lower()
        value = {snake(key): item for key, item in raw.items()}
        value['decisions'] = [{snake(key): item for key, item in decision.items()}
                              for decision in value['decisions']]
        value.update(version=1, policy='closed-invalid-pivot-selection-v1')
        if raw['Status'] == 'removed_invalid_private_pivot_selection':
            if (pivot.get('exact_lexical_footprint_verified') is not True
                    or pivot.get('all_other_zip_payloads_preserved') is not True
                    or pivot['private_sha256'] != raw['PreparedSha256']
                    or pivot['source_sha256'] != row['source_sha256']
                    or row['preparation']['Status'] == 'normalized_private_sheet_ids'):
                raise ValueError('Unqualified Pivot preparation composition or footprint')
        elif pivot.get('no_edit_verified') is not True:
            raise ValueError('No-op Pivot preparation lacks byte identity')
        expected[row['source_sha256']] = value
    return expected


def verify_pivot_selection_sources(record, receipt, report, stage_path, package_audit_path):
    verify_sheet_id_sources(record, receipt, report, stage_path, package_audit_path)
    expected = expected_pivot_preparations(package_audit_path)
    for lane, key in [('O', 'original_sha256'), ('SD', 'candidate_sha256')]:
        raw = record[key]
        if raw not in expected:
            raise ValueError('Source requires a new independent Pivot package audit')
        actual = report['capture_preparation'][lane]['invalid_pivot_selection_preparation']
        if json.dumps(actual, sort_keys=True) != json.dumps(expected[raw], sort_keys=True):
            raise ValueError('Native Pivot preparation differs from the independent private copy')
    return True
