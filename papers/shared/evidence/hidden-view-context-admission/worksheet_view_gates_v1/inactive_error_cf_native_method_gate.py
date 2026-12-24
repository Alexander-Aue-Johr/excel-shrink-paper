"""Pure workflow sanity checks for the admitted inactive-error CF exclusion family."""
from .column_native_method_gate import matches_column_native_method, rectangle

REASON = 'constant-error-expression-never-applies'


def matches_inactive_error_cf_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if not matches_column_native_method(record, receipt, report,
                                        binary_sha256=binary_sha256, capture_policy=capture_policy):
        return False
    pairs = report.get('conditional_formatting')
    if not isinstance(pairs, list):
        return False
    for pair in pairs:
        if not isinstance(pair, dict) or not isinstance(pair.get('decisions'), list):
            return False
        for decision in pair['decisions']:
            if not isinstance(decision, dict):
                return False
            reason = decision.get('reason')
            if not isinstance(reason, str):
                return False
            if not reason.startswith('constant-error-expression'):
                continue
            if not valid_inactive_error_decision(decision, pair, report):
                return False
    return True


def valid_inactive_error_decision(decision, pair, report):
    if (decision.get('reason') != REASON or decision.get('outcome') != 'excluded'
            or decision.get('catalogue_side') != 'both'):
        return False
    if not any(c.get('left') == pair.get('left') and c.get('right') == pair.get('right')
               for c in report.get('comparisons', [])):
        return False
    if not isinstance(decision.get('sheet'), str) or not decision['sheet']:
        return False
    index = decision.get('block_index')
    if type(index) is not int or index < 0:
        return False
    for field in ['changed_inputs', 'referenced_input_changes', 'referenced_formula_observations',
                  'formula_input_observations', 'layout_rows']:
        if type(decision.get(field)) is not int or decision[field] != 0:
            return False
    area = decision.get('comparison_extent')
    if not isinstance(area, dict) or any(type(area.get(k)) is not int for k in ['top','bottom','left','right']):
        return False
    if not (area['top'] == area['left'] == 1 and 1 <= area['bottom'] <= 1048576
            and 1 <= area['right'] <= 16384):
        return False
    application = decision.get('sqref')
    if not isinstance(application, str) or not application.split():
        return False
    return all(rectangle(address) is not None for address in application.split())
