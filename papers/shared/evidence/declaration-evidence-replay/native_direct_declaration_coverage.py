"""Attach exact native declaration proofs while preserving all pixel observations."""


DECLARATION_METHODS = {
    'native_identity_empty_veryhidden_materialization_verified': (
        'native_identity_empty_veryhidden_materialization_verified',
        'native_identity_materialization_no_paired_pixels'),
    'paired_native_empty_veryhidden_declarations_verified': (
        'paired_native_empty_veryhidden_materialization_verified',
        'native_empty_veryhidden_materialization_no_paired_pixels'),
    'paired_native_empty_veryhidden_officejs_properties_verified': (
        'paired_native_empty_veryhidden_officejs_properties_verified',
        'native_empty_veryhidden_officejs_properties_no_paired_pixels'),
}


def attach_declaration_evidence(row, record):
    if not declaration_pair_matches(row, record):
        raise ValueError('Native declaration evidence belongs to another input pair')
    if record['status'] not in DECLARATION_METHODS:
        raise ValueError('Native declaration evidence has an incompatible scope')
    if (record['status'] == 'native_identity_empty_veryhidden_materialization_verified'
            and row.get('original_sha256') != row.get('sheetshrink_sha256')):
        raise ValueError('Original-only materialization requires byte-identical input archives')
    issues = [sheet for sheet in row.get('worksheets', []) if sheet.get('issue')]
    names = {sheet['name'] for sheet in issues}
    if not issues or names != set(record['declaration_names']):
        raise ValueError('Native declaration proof does not cover exactly the unresolved sheets')
    if any(sheet['issue'] != 'empty_sheet_relationship_id' or sheet.get('state') != 'veryHidden'
           or sheet.get('relationship_id') for sheet in issues):
        raise ValueError('Unsupported declaration issue or state')
    resolution, validation_status = DECLARATION_METHODS[record['status']]
    row['native_declaration_evidence'] = record
    for sheet in issues:
        sheet['declaration_issue_resolution'] = resolution
        sheet['validation_status'] = validation_status
        sheet['declaration_evidence_source_sha256'] = record['source_audit_sha256']
    # The property evidence cannot create a missing pixel/workflow observation.
    observations = [item for item in row.get('evidence_candidates', []) if item.get('methodology_status') in (
        'current_native_verified_workflow', 'native_reused_via_identical_zip_payloads')]
    eligible_statuses = {
        'producer_revision_native_done_sheet_declarations_unresolved',
        'native_comparison_done_sheet_declarations_unresolved',
    }
    if observations and row['sheetshrink_validation_status'] in eligible_statuses:
        if any((item.get('effective_candidate_sha256', item['candidate_sha256']) != row['sheetshrink_sha256']
                or item['original_sha256'] != row['original_sha256']) for item in observations):
            raise ValueError('Existing qualified native observation belongs to another input pair')
        if row.get('capture_extent_review_required'):
            status = 'producer_revision_native_capture_extent_requires_review'
        else:
            native = any(item['methodology_status'] == 'current_native_verified_workflow' for item in observations)
            prefix = 'native_current_workflow_completed' if native else 'producer_payload_reused_native'
            status = prefix + ('_with_findings' if any(item['different_regions'] for item in observations) else '_no_differences')
        row['sheetshrink_validation_status'] = status
        row['native_comparison_result'] = status
    return row


def declaration_issue_unresolved(sheet, row):
    if not sheet.get('issue'):
        return False
    record = row.get('native_declaration_evidence')
    if not record:
        return True
    exact_pair = declaration_pair_matches(row, record)
    return not (
        exact_pair
        and record.get('status') in DECLARATION_METHODS
        and sheet['name'] in record['declaration_names']
        and sheet['issue'] == 'empty_sheet_relationship_id'
        and sheet.get('state') == 'veryHidden'
        and not sheet.get('relationship_id')
        and sheet.get('declaration_issue_resolution') == DECLARATION_METHODS[record['status']][0]
        and sheet.get('declaration_evidence_source_sha256') == record['source_audit_sha256']
    )


def declaration_pair_matches(row, record):
    if (row['corpus'], row['name'], row.get('original_sha256')) != (
            record['corpus'], record['name'], record['original_sha256']):
        return False
    effective = record.get('effective_candidate_sha256', record['candidate_sha256'])
    if effective != row.get('sheetshrink_sha256'):
        return False
    if effective == record['candidate_sha256']:
        return True
    bridge = record.get('producer_payload_identity_bridge', {})
    lineage = row.get('producer_revision_lineage', {})
    if bridge.get('version') == 2:
        direct = bridge.get('direct_observed_payload_bridge', {})
        return (
            bridge.get('status') == 'observed_declaration_candidate_and_current_payloads_identical'
            and bridge.get('observed_candidate_sha256') == record['candidate_sha256']
            and bridge.get('current_candidate_sha256') == effective
            and bridge.get('closed_audit_record_sha256') == lineage.get('audit_record_sha256')
            and bridge.get('closed_audit_binding') == lineage.get('closed_audit')
            and bridge.get('new_native_execution_performed') is False
            and lineage.get('zip_part_payloads_identical') is True
            and direct.get('status') == 'actual_observed_and_current_candidate_payloads_identical'
            and direct.get('original_sha256') == row['original_sha256']
            and direct.get('observed_candidate_sha256') == record['candidate_sha256']
            and direct.get('current_candidate_sha256') == effective
            and direct.get('prior_revision_candidate_sha256') == lineage.get('prior_candidate_sha256')
            and direct.get('closed_audit_record_sha256') == lineage.get('audit_record_sha256')
            and direct.get('receipt_sha256') == record.get('receipt_sha256')
            and direct.get('new_native_execution_performed') is False
            and (
                direct.get('observed_map_source') == 'fresh_direct_observed_zip_payload_scan'
                or (direct.get('observed_map_source') == 'fresh_archive_identity_to_closed_prior_audit_map'
                    and direct.get('observed_candidate_sha256') == lineage.get('prior_candidate_sha256'))
            )
            and direct.get('current_map_source') == 'fresh_archive_identity_to_closed_current_audit_map'
            and isinstance(direct.get('zip_parts'), int) and direct['zip_parts'] > 0
            and isinstance(direct.get('zip_payload_map_sha256'), str)
            and len(direct['zip_payload_map_sha256']) == 64
        )
    if bridge.get('version', 1) != 1:
        return False
    return (
        bridge.get('status') == 'observed_declaration_candidate_and_current_payloads_identical'
        and bridge.get('observed_candidate_sha256') == record['candidate_sha256']
        and bridge.get('current_candidate_sha256') == effective
        and bridge.get('closed_audit_record_sha256') == lineage.get('audit_record_sha256')
        and bridge.get('closed_audit_binding') == lineage.get('closed_audit')
        and bridge.get('new_native_execution_performed') is False
        and lineage.get('prior_candidate_sha256') == record['candidate_sha256']
        and lineage.get('zip_part_payloads_identical') is True
    )
