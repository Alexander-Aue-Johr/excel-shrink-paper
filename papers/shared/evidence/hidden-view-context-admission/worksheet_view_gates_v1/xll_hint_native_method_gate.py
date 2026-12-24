"""Require bounded-preparation provenance in addition to the existing native workflow."""
from .chart_warning_native_method_gate import matches_chart_warning_native_method


def valid_xll_hint_preparation(report):
    preparation = report.get('capture_preparation')
    if not isinstance(preparation, dict):
        return False
    for lane in ['O', 'SD']:
        value = preparation.get(lane)
        if not isinstance(value, dict):
            return False
        hints = value.get('xll_error_hint_preparation')
        if not isinstance(hints, dict):
            return False
        if (type(hints.get('version')) is not int or hints['version'] != 1
                or hints.get('policy') != 'known-xll-error-ca-v1'):
            return False
        for field in ['cleared_hints', 'inspected_worksheets', 'budget_skipped_worksheets']:
            if type(hints.get(field)) is not int or hints[field] < 0:
                return False
        if hints['cleared_hints'] > 0 and hints['inspected_worksheets'] == 0:
            return False
    return True


def matches_xll_hint_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    return (
        matches_chart_warning_native_method(
            record, receipt, report,
            binary_sha256=binary_sha256, capture_policy=capture_policy,
        )
        and valid_xll_hint_preparation(report)
    )
