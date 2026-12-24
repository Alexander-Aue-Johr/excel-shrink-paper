"""Pure paired-workflow checks with explicit admitted runtime identities."""



def raw_inventory_identity_matches(record, report):
    inventory = report.get('workbook_inventory', {})
    view = report.get('observation_view')
    if view is None:
        return ('raw_input_identity' not in record
                and inventory.get('original_sha256') == record.get('original_sha256'))
    raw = record.get('raw_input_identity')
    if not isinstance(raw, dict) or set(raw) != {'original_sha256', 'candidate_sha256'}:
        return False
    original, candidate = view.get('original', {}), view.get('default', {})
    return (inventory.get('original_sha256') == raw['original_sha256']
            and original.get('source_sha256') == raw['original_sha256']
            and candidate.get('source_sha256') == raw['candidate_sha256']
            and original.get('prepared_sha256') == record.get('original_sha256')
            and candidate.get('prepared_sha256') == record.get('candidate_sha256'))


def matches_paired_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    if record.get('capture_policy') != capture_policy or report.get('capture_policy') != capture_policy:
        return False
    if set(receipt.get('binary_hashes', {}).values()) != {binary_sha256}:
        return False
    if receipt.get('status') not in ('completed_no_differences', 'completed_with_findings'):
        return False
    for phase in ('native', 'retention'):
        execution = receipt.get(phase, {})
        if execution.get('returncode') != 0:
            return False
        if execution.get('job_counters', {}).get('active_processes') != 0:
            return False
    if receipt.get('original_sha256') != record.get('original_sha256'):
        return False
    if receipt.get('sheetshrink_sha256') != record.get('candidate_sha256'):
        return False
    inventory = report.get('workbook_inventory', {})
    preparations = report.get('capture_preparation', {})
    return (
        report.get('status') == 'completed_with_limitations'
        and report.get('execution_strategy') == 'paired-inplace-rebuild-v1'
        and inventory.get('complete') is True
        and raw_inventory_identity_matches(record, report)
        and all(isinstance(preparations.get(lane, {}).get('legacy_shared_revision_headers_unlinked'), bool)
                for lane in ('O', 'SD'))
        and record.get('rebuilt_comparison_present') is True
        and any(pair.get('left') == 'OR' and pair.get('right') == 'SDR'
                for pair in report.get('comparisons', []))
    )
