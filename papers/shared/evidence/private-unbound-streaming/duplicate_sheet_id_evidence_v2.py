"""Bind ID metadata to independent package audits and unchanged native sidecars."""

import json
from pathlib import Path
import re

from formula_reference_notice_evidence import verify_formula_notice_sources


def expected_preparations(audit_path):
    audit = json.loads(Path(audit_path).read_bytes())
    if audit['status'] != 'all_private_package_footprints_verified':
        raise ValueError('Package audit is incomplete')
    result = {}
    for row in audit['records']:
        if row.get('source_unchanged') is not True:
            raise ValueError('Package audit did not preserve source identity')
        if row['source_sha256'] in result:
            raise ValueError('Ambiguous source preparation')
        raw = row['preparation']
        def snake(value):
            return re.sub(r'(?<!^)(?=[A-Z])', '_', value).lower()
        value = {snake(key): item for key, item in raw.items()}
        value['sheets'] = [{snake(key): item for key, item in sheet.items()} for sheet in value['sheets']]
        unbound_indices = value.pop('unbound_very_hidden_indices', [])
        if unbound_indices:
            if (row.get('unbound_declarations_verified') is not True
                    or row.get('unbound_declaration_indices') != unbound_indices):
                raise ValueError('Unbound declaration closure was not independently audited')
            value.update(version=2,
                         policy='closed-local-sheet-id-normalization-with-unbound-veryhidden-v2',
                         unbound_veryhidden_indices=unbound_indices)
        else:
            value.update(version=1, policy='closed-local-sheet-id-normalization-v1')
        if raw['Status'] == 'normalized_private_sheet_ids':
            if row.get('namespace_declarations_preserved') is not True:
                raise ValueError('Normalization lacks namespace evidence')
            if row['private_sha256'] != raw['PreparedSha256']:
                raise ValueError('Private normalized hash is not bound')
        elif row.get('no_edit_verified') is not True:
            raise ValueError('No-op package was not independently verified')
        result[row['source_sha256']] = value
    return result


def verify_sheet_id_sources(record, receipt, report, stage_path, package_audit_path):
    verify_formula_notice_sources(record, receipt, stage_path)
    expected = expected_preparations(package_audit_path)
    for lane, key in [('O', 'original_sha256'), ('SD', 'candidate_sha256')]:
        raw_hash = record[key]
        if raw_hash not in expected:
            raise ValueError('Source requires a new independent private-package audit')
        actual = dict(report['capture_preparation'][lane]['duplicate_sheet_id_preparation'])
        reference = dict(expected[raw_hash])
        # Wall-clock cost varies per private copy; all substantive fields remain exact.
        actual.pop('elapsed_milliseconds')
        reference.pop('elapsed_milliseconds')
        if json.dumps(actual, sort_keys=True) != json.dumps(reference, sort_keys=True):
            raise ValueError('Native ID preparation differs from the independently audited copy')
    return True
