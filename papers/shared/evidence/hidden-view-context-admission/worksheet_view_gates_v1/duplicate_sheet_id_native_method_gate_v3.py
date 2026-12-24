"""Require typed, source-bound private-ID preparation and the full131 workflow."""

import json
import re

from .formula_reference_notice_native_method_gate import matches_formula_notice_native_method

POLICY = 'closed-local-sheet-id-normalization-v1'
UNBOUND_POLICY = 'closed-local-sheet-id-normalization-with-unbound-veryhidden-v2'
LARGE_POLICY = 'closed-large-worksheet-id-reference-v3'
LARGE_FIELDS = {'inspection_xml_budget_bytes', 'dom_part_budget_bytes', 'reference_inspection_mode'}
COUNTS = {'inspected_xml_parts', 'inspected_xml_bytes', 'local_scope_indices',
          'external_cache_indices', 'sheet_count', 'duplicate_ids', 'package_parts',
          'package_uncompressed_bytes', 'elapsed_milliseconds'}
FIELDS = COUNTS | {'version', 'policy', 'status', 'reason', 'calc_chain_removed',
                   'source_sha256', 'prepared_sha256', 'workbook_xml_sha256',
                   'sheets', 'changed_parts'}


def same_json(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def sha256(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def valid_id_preparation(value, raw_source_sha256):
    if not isinstance(value, dict):
        return False
    unbound_version = type(value.get('version')) is int and value['version'] == 2
    large_version = type(value.get('version')) is int and value['version'] == 3
    expected_fields = FIELDS | {'unbound_veryhidden_indices'} if unbound_version or large_version else FIELDS
    if large_version:
        expected_fields |= LARGE_FIELDS
    if set(value) != expected_fields:
        return False
    if large_version:
        if (value['policy'] != LARGE_POLICY
                or type(value['inspection_xml_budget_bytes']) is not int
                or value['inspection_xml_budget_bytes'] != 128 * 1024**2
                or type(value['dom_part_budget_bytes']) is not int
                or value['dom_part_budget_bytes'] != 8 * 1024**2
                or value['reference_inspection_mode'] != 'forward-only-large-worksheets'
                or type(value['inspected_xml_bytes']) is not int
                or not 32 * 1024**2 < value['inspected_xml_bytes'] <= 128 * 1024**2
                or not isinstance(value['unbound_veryhidden_indices'], list)):
            return False
    elif unbound_version:
        if value['policy'] != UNBOUND_POLICY or value['status'] != 'normalized_private_sheet_ids':
            return False
    elif type(value['version']) is not int or value['version'] != 1 or value['policy'] != POLICY:
        return False
    if any(type(value[key]) is not int or not 0 <= value[key] < 2**64 for key in COUNTS):
        return False
    if type(value['calc_chain_removed']) is not bool:
        return False
    if not isinstance(value['sheets'], list) or not isinstance(value['changed_parts'], list):
        return False
    reason = value['reason']
    if not isinstance(reason, str) or not reason or len(reason) > 4096:
        return False
    if value['status'] in ['not_applicable', 'rejected']:
        if large_version and (value['status'] != 'rejected' or value['unbound_veryhidden_indices']):
            return False
        return (not value['sheets'] and not value['changed_parts']
                and value['calc_chain_removed'] is False
                and value['source_sha256'] is None and value['prepared_sha256'] is None
                and (value['status'] != 'not_applicable' or reason == 'unique_sheet_ids'))
    if value['status'] != 'normalized_private_sheet_ids' or reason != 'closed_sheet_id_reference_package':
        return False
    if (value['source_sha256'] != raw_source_sha256
            or not all(sha256(value[key]) for key in ['source_sha256', 'prepared_sha256', 'workbook_xml_sha256'])
            or value['source_sha256'] == value['prepared_sha256']):
        return False
    if not (2 <= value['sheet_count'] <= 16384
            and 1 <= value['package_parts'] <= 4096
            and 1 <= value['inspected_xml_parts'] <= value['package_parts']
            and 1 <= value['inspected_xml_bytes'] <= (128 if large_version else 32)*1024**2
            and value['inspected_xml_bytes'] <= value['package_uncompressed_bytes'] <= 512*1024**2):
        return False
    expected = ['xl/workbook.xml']
    if value['calc_chain_removed']:
        expected += ['xl/_rels/workbook.xml.rels', '[Content_Types].xml']
    if value['changed_parts'] != expected or len(value['sheets']) != value['sheet_count']:
        return False
    unbound_indices = value.get('unbound_veryhidden_indices', [])
    if (unbound_version or large_version) and (
            not isinstance(unbound_indices, list) or (unbound_version and not unbound_indices)
            or any(type(index) is not int or not 0 <= index < value['sheet_count'] for index in unbound_indices)
            or unbound_indices != sorted(set(unbound_indices))):
        return False
    unbound_indices = set(unbound_indices)
    old_ids, names, relationships = set(), set(), set()
    for index, sheet in enumerate(value['sheets'], 1):
        if not isinstance(sheet, dict) or set(sheet) != {'name', 'relationship_id', 'original_id', 'replacement_id'}:
            return False
        if (type(sheet['original_id']) is not int or not 1 <= sheet['original_id'] <= 2**32-1
                or type(sheet['replacement_id']) is not int or sheet['replacement_id'] != index):
            return False
        name, relationship = sheet['name'], sheet['relationship_id']
        if not isinstance(name, str) or not name or not isinstance(relationship, str):
            return False
        if (not relationship) != (index - 1 in unbound_indices):
            return False
        if name.casefold() in names or (relationship and relationship in relationships):
            return False
        old_ids.add(sheet['original_id'])
        names.add(name.casefold())
        if relationship:
            relationships.add(relationship)
    return value['duplicate_ids'] == len(value['sheets']) - len(old_ids) > 0


def matches_sheet_id_native_method(record, receipt, report, **parameters):
    if not matches_formula_notice_native_method(record, receipt, report, **parameters):
        return False
    preparations = []
    for lane, key in [('O', 'original_sha256'), ('SD', 'candidate_sha256')]:
        preparation = report.get('capture_preparation', {}).get(lane, {})
        value = preparation.get('duplicate_sheet_id_preparation')
        if not valid_id_preparation(value, record.get(key)):
            return False
        metrics = receipt['opening_notice_evidence']['lanes'][lane]['metrics']['value']
        if not same_json(value, metrics.get('clients', {}).get('one', {}).get('duplicate_sheet_id_preparation')):
            return False
        if value['status'] == 'normalized_private_sheet_ids':
            # Combined final-flag/name edits need separate qualification; do not
            # silently extend the private-copy reference-closure argument.
            if preparation.get('marked_final_preparation', {}).get('status') == 'cleared_private_final':
                return False
            if preparation.get('unused_print_alias_preparation', {}).get('renamed_names') != 0:
                return False
        preparations.append(value)
    normalized = [p['status'] == 'normalized_private_sheet_ids' for p in preparations]
    if any(normalized):
        if not all(normalized):
            return False
        left, right = preparations
        return (left['workbook_xml_sha256'] == right['workbook_xml_sha256']
                and same_json(left['sheets'], right['sheets'])
                and left['calc_chain_removed'] == right['calc_chain_removed'])
    return True
