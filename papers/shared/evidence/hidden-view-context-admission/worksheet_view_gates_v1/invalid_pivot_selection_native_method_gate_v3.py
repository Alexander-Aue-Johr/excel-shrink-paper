"""Require typed, source-bound private Pivot selection evidence and full prior workflow."""
import json
import re

from .duplicate_sheet_id_native_method_gate_v3 import matches_sheet_id_native_method

POLICY = 'closed-invalid-pivot-selection-v1'
FIELDS = {'version', 'policy', 'status', 'reason', 'package_parts', 'inspected_xml_bytes',
          'source_sha256', 'prepared_sha256', 'changed_parts', 'decisions'}
DECISION_FIELDS = {'worksheet_part', 'pivot_part', 'field_index', 'item_count',
                   'invalid_indices', 'removed_xml_sha256'}


def same_json(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def sha256(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def bounded_integer(value, upper):
    return type(value) is int and 0 <= value <= upper


def valid_pivot_preparation(value, raw_source_sha256):
    if not isinstance(value, dict) or set(value) != FIELDS:
        return False
    if type(value['version']) is not int or value['version'] != 1 or value['policy'] != POLICY:
        return False
    if (not bounded_integer(value['package_parts'], 4096)
            or not bounded_integer(value['inspected_xml_bytes'], 40 * 1024**2)):
        return False
    reason = value['reason']
    if not isinstance(reason, str) or not reason or len(reason) > 256:
        return False
    if not isinstance(value['changed_parts'], list) or not isinstance(value['decisions'], list):
        return False
    if value['status'] in ['not_applicable', 'rejected']:
        return (not value['changed_parts'] and not value['decisions']
                and value['source_sha256'] is None and value['prepared_sha256'] is None
                and (value['status'] != 'not_applicable' or reason == 'no_invalid_saved_pivot_selection'))
    if (value['status'] != 'removed_invalid_private_pivot_selection'
            or reason != 'view_item_index_outside_owned_pivot_field'
            or value['source_sha256'] != raw_source_sha256
            or not sha256(value['source_sha256']) or not sha256(value['prepared_sha256'])
            or value['source_sha256'] == value['prepared_sha256']
            or not 1 <= value['package_parts'] <= 4096
            or not 1 <= value['inspected_xml_bytes'] <= 32 * 1024**2
            or not 1 <= len(value['changed_parts']) <= 4096
            or not 1 <= len(value['decisions']) <= 4096):
        return False
    parts = value['changed_parts']
    if (any(not isinstance(part, str) or re.fullmatch(r'xl/worksheets/sheet[0-9]+\.xml', part) is None for part in parts)
            or len(parts) != len(set(parts))):
        return False
    observed = set()
    for decision in value['decisions']:
        if not isinstance(decision, dict) or set(decision) != DECISION_FIELDS:
            return False
        worksheet, pivot = decision['worksheet_part'], decision['pivot_part']
        if (not isinstance(worksheet, str) or worksheet not in parts or not isinstance(pivot, str)
                or re.fullmatch(r'xl/pivotTables/pivotTable[0-9]+\.xml', pivot) is None
                or not bounded_integer(decision['field_index'], 16383)
                or not bounded_integer(decision['item_count'], 1_000_000)
                or not sha256(decision['removed_xml_sha256'])):
            return False
        indices = decision['invalid_indices']
        if (not isinstance(indices, list) or not 1 <= len(indices) <= 16384
                or any(not bounded_integer(index, 2**32 - 1) or index < decision['item_count'] for index in indices)):
            return False
        observed.add(worksheet)
    return observed == set(parts)


def matches_pivot_selection_native_method(record, receipt, report, **parameters):
    if not matches_sheet_id_native_method(record, receipt, report, **parameters):
        return False
    for lane, key in [('O', 'original_sha256'), ('SD', 'candidate_sha256')]:
        preparations = report.get('capture_preparation', {}).get(lane, {})
        value = preparations.get('invalid_pivot_selection_preparation')
        if not valid_pivot_preparation(value, record.get(key)):
            return False
        metrics = receipt['opening_notice_evidence']['lanes'][lane]['metrics']['value']
        native_value = metrics.get('clients', {}).get('one', {}).get('invalid_pivot_selection_preparation')
        if not same_json(value, native_value):
            return False
        if value['status'] == 'removed_invalid_private_pivot_selection':
            # Combined ID/final/name normalization needs a separate qualification.
            if preparations['duplicate_sheet_id_preparation']['status'] == 'normalized_private_sheet_ids':
                return False
            if preparations['marked_final_preparation']['status'] == 'cleared_private_final':
                return False
            if preparations['unused_print_alias_preparation']['renamed_names'] != 0:
                return False
    return True
