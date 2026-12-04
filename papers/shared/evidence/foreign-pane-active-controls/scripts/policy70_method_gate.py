"""Pure method checks for policy70; input and artifact binding is the caller's job."""

BINARY = 'b7cf80b15cda9c2393fcc3b0610b9129cc582199e65733c115caa91e321a37bf'
POLICY = 'targeted-content-grid-v70'


def matches_policy70_method(record, receipt, report):
    if record.get('status') != 'input_and_bundle_verified':
        return False
    if record.get('capture_policy') != POLICY or report.get('capture_policy') != POLICY:
        return False
    if set(receipt.get('binary_hashes', {}).values()) != {BINARY}:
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
        and inventory.get('original_sha256') == record.get('original_sha256')
        and all(isinstance(preparations.get(lane, {}).get('legacy_shared_revision_headers_unlinked'), bool)
                for lane in ('O', 'SD'))
        and record.get('rebuilt_comparison_present') is True
        and any(pair.get('left') == 'OR' and pair.get('right') == 'SDR'
                for pair in report.get('comparisons', []))
    )
