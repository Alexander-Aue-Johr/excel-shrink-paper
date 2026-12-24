"""Validate warning metadata without changing the existing capture-verdict rules."""

from datetime import datetime

from .inactive_error_cf_native_method_gate import matches_inactive_error_cf_native_method

MESSAGE = (
    'Negative or zero values cannot be plotted correctly on log charts. '
    'Only positive values can be interpreted on a logarithmic scale.'
)


def valid_warning(record):
    if not isinstance(record, dict):
        return False
    if (record.get('kind') != 'logarithmic_chart_nonpositive_values'
            or record.get('action') != 'acknowledge_information'
            or record.get('names') != [MESSAGE]):
        return False
    for field in ['pid', 'process_started_unix_ms', 'handle']:
        if type(record.get(field)) is not int or record[field] <= 0:
            return False
    try:
        timestamp = datetime.fromisoformat(record['observed_at'])
    except (KeyError, TypeError, ValueError):
        return False
    return timestamp.tzinfo is not None


def matches_chart_warning_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if not matches_inactive_error_cf_native_method(
        record, receipt, report, binary_sha256=binary_sha256, capture_policy=capture_policy,
    ):
        return False
    for comparison in report.get('comparisons', []):
        for chart in comparison.get('charts', []):
            for key in ['left_warning_acknowledgements', 'right_warning_acknowledgements']:
                warnings = chart.get(key, [])
                if not isinstance(warnings, list) or not all(valid_warning(item) for item in warnings):
                    return False
                if warnings and chart.get('pixels_compared') is not True:
                    return False
    return True
