"""Require bounded unused-alias preparation evidence on both native lanes."""
import re
from .xll_hint_native_method_gate import matches_xll_hint_native_method

REJECTION_REASONS = {
    'workbook_missing', 'unsupported_workbook_namespace', 'ambiguous_sheet_names',
    'ambiguous_package_path', 'opaque_or_external_binding', 'unsupported_binary_part',
    'unresolved_defined_name_expression', 'name_reference_or_encoded_token',
    'nonconstant_formula', 'unsupported_external_relationship',
    'unsupported_alias_scope_or_expression', 'unsupported_alias_attributes',
    'replacement_name_collision', 'content_types_missing', 'unsupported_content_types',
    'duplicate_content_type', 'inspection_budget_exceeded',
}


def valid_alias_preparation(value, source_sha256):
    if not isinstance(value, dict):
        return False
    version = value.get('version')
    if type(version) is not int or version not in [1, 2, 3, 4]:
        return False
    extended = version >= 2
    policies = {1: 'unused-reserved-print-names-v1',
                2: 'closed-contains-errors-local-a1-v2',
                3: 'closed-local-name-dependencies-v3',
                4: 'closed-shared-local-name-dependencies-v4'}
    if value.get('policy') != policies[version]:
        return False
    common = {'version', 'policy', 'status', 'reason', 'inspected_xml_parts',
              'inspected_xml_bytes', 'constant_formulas', 'renamed_names',
              'renames', 'source_sha256', 'prepared_sha256'}
    count_keys = [] if version == 1 else ['independent_conditional_formulas']
    if version >= 3:
        count_keys += ['independent_local_formulas', 'independent_chart_references']
    if version == 4:
        count_keys += ['independent_shared_formulas']
    if set(value) != common.union(count_keys):
        return False
    inspected = value.get('inspected_xml_bytes')
    if type(inspected) is not int:
        return False
    for key in count_keys:
        count = value.get(key)
        if type(count) is not int or not 0 <= count <= inspected:
            return False
    if version == 2 and value['independent_conditional_formulas'] == 0:
        return False
    if version == 3 and not (value['independent_local_formulas'] > 0 or
                             value['independent_chart_references'] > 0):
        return False
    if version == 4 and value['independent_shared_formulas'] == 0:
        return False
    for field in ['inspected_xml_parts', 'inspected_xml_bytes', 'constant_formulas', 'renamed_names']:
        if type(value.get(field)) is not int or value[field] < 0:
            return False
    if value['inspected_xml_parts'] > 4098 or value['inspected_xml_bytes'] > 16 * 1024 * 1024:
        return False
    renames = value.get('renames')
    if not isinstance(renames, list) or len(renames) != value['renamed_names']:
        return False
    status = value.get('status')
    if status == 'renamed_unused_aliases':
        reason = {1: 'closed_constant_formula_package',
                  2: 'closed_local_error_predicate_package',
                  3: 'closed_local_name_independent_package',
                  4: 'closed_shared_local_name_independent_package'}[version]
        if not renames or value.get('reason') != reason:
            return False
        if value['inspected_xml_parts'] == 0 or value.get('source_sha256') != source_sha256:
            return False
        for field in ['source_sha256', 'prepared_sha256']:
            if not isinstance(value.get(field), str) or not re.fullmatch('[0-9a-f]{64}', value[field]):
                return False
        if value['source_sha256'] == value['prepared_sha256']:
            return False
    elif status in ['not_applicable', 'rejected']:
        if extended and status == 'not_applicable':
            return False
        if renames or value.get('source_sha256') is not None or value.get('prepared_sha256') is not None:
            return False
        expected = {'no_plain_reserved_alias'} if status == 'not_applicable' else REJECTION_REASONS
        if value.get('reason') not in expected:
            return False
    else:
        return False
    scoped_names, replacements = set(), set()
    for rename in renames:
        if not isinstance(rename, dict):
            return False
        name, scope = rename.get('original_name'), rename.get('local_sheet_index')
        if name not in ['Print_Area', 'Print_Titles'] or type(scope) is not int or scope < 0:
            return False
        expression = rename.get('expression_sha256')
        replacement = rename.get('replacement')
        if not isinstance(expression, str) or not re.fullmatch('[0-9a-f]{64}', expression):
            return False
        if not isinstance(replacement, str) or not re.fullmatch(f'_DSV_unused_{name}_S{scope}_[0-9a-f]{{12}}', replacement):
            return False
        if (name, scope) in scoped_names or replacement.lower() in replacements:
            return False
        scoped_names.add((name, scope))
        replacements.add(replacement.lower())
    return True


def matches_unused_alias_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if not matches_xll_hint_native_method(record, receipt, report,
            binary_sha256=binary_sha256, capture_policy=capture_policy):
        return False
    preparation = report.get('capture_preparation')
    if not isinstance(preparation, dict):
        return False
    for lane, field in [('O', 'original_sha256'), ('SD', 'candidate_sha256')]:
        item = preparation.get(lane)
        if not isinstance(item, dict) or not valid_alias_preparation(
                item.get('unused_print_alias_preparation'), record.get(field)):
            return False
    return True
