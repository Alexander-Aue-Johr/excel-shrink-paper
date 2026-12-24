"""Require separately identified arithmetic preparation and the full native workflow."""

from .external_range_notice_native_method_gate import matches_notice_native_method

POLICY = 'local-scalar-arithmetic-error-ca-v1'


def matches_arithmetic_hint_native_method(record, receipt, report, **parameters):
    if not matches_notice_native_method(record, receipt, report, **parameters):
        return False
    for lane, resident in [('O', 'O'), ('SD', 'SD')]:
        preparation = report.get('capture_preparation', {}).get(lane, {})
        hints = preparation.get('xll_error_hint_preparation')
        if not isinstance(hints, dict):
            return False
        arithmetic = hints.get('arithmetic_error_hint_preparation')
        if not isinstance(arithmetic, dict) or set(arithmetic) != {'version', 'policy', 'cleared_hints'}:
            return False
        count = arithmetic['cleared_hints']
        if (type(arithmetic['version']) is not int or arithmetic['version'] != 1
                or arithmetic['policy'] != POLICY or type(count) is not int or count < 0):
            return False
        if count and hints.get('inspected_worksheets', 0) <= 0:
            return False
        # A report cannot rename, omit or invent preparation performed by the
        # actual resident. The caller additionally binds these metrics to disk.
        metrics = receipt['opening_notice_evidence']['lanes'][resident]['metrics']['value']
        if hints != metrics.get('clients', {}).get('one', {}).get('xll_error_hint_preparation'):
            return False
    return True
