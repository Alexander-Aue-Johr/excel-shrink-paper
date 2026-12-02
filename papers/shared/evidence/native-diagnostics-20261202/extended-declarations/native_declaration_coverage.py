"""Attach exact native declaration proofs while preserving all pixel observations."""


def attach_declaration_evidence(row, record):
    if (row['corpus'], row['name'], row.get('original_sha256'), row.get('sheetshrink_sha256')) != (
            record['corpus'], record['name'], record['original_sha256'], record['candidate_sha256']):
        raise ValueError('Native declaration evidence belongs to another input pair')
    if record['status'] != 'paired_native_empty_veryhidden_declarations_verified':
        raise ValueError('Native declaration evidence has an incompatible scope')
    issues = [sheet for sheet in row.get('worksheets', []) if sheet.get('issue')]
    names = {sheet['name'] for sheet in issues}
    if not issues or names != set(record['declaration_names']):
        raise ValueError('Native declaration proof does not cover exactly the unresolved sheets')
    if any(sheet['issue'] != 'empty_sheet_relationship_id' or sheet.get('state') != 'veryHidden'
           or sheet.get('relationship_id') for sheet in issues):
        raise ValueError('Unsupported declaration issue or state')
    row['native_declaration_evidence'] = record
    for sheet in issues:
        sheet['declaration_issue_resolution'] = 'paired_native_empty_veryhidden_materialization_verified'
        sheet['validation_status'] = 'native_empty_veryhidden_materialization_no_paired_pixels'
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
