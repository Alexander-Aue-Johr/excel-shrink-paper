"""Require exact legacy-date preparation in addition to the complete129 workflow."""

from .arithmetic_hint_native_method_gate import matches_arithmetic_hint_native_method

POLICY = 'exact-legacy-eomonth-error-ca-v1'


def matches_legacy_date_native_method(record, receipt, report, **parameters):
    if not matches_arithmetic_hint_native_method(record, receipt, report, **parameters):
        return False
    for lane in ['O', 'SD']:
        hints = report['capture_preparation'][lane]['xll_error_hint_preparation']
        date = hints.get('legacy_date_error_hint_preparation')
        if not isinstance(date, dict) or set(date) != {'version', 'policy', 'cleared_hints'}:
            return False
        count = date['cleared_hints']
        if (type(date['version']) is not int or date['version'] != 1
                or date['policy'] != POLICY or type(count) is not int or count < 0):
            return False
        if count and hints['inspected_worksheets'] <= 0:
            return False
        # The129 gate already requires exact equality of the whole preparation
        # envelope with source-bound resident metrics, including this new field.
    return True
