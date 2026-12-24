"""Independently require complete private-final preparation evidence on both lanes."""
import re
from .direct_chart_sheet_native_method_gate import matches_direct_chart_sheet_native_method

LIMITS = {
    'package_parts':4096, 'inspected_metadata_parts':8192,
    'inspected_metadata_bytes':64*1024**2, 'inspected_worksheet_parts':1024,
    'inspected_worksheet_bytes':2*1024**3, 'cell_formulas':1_000_000_000,
    'auxiliary_formulas':1_000_000_000, 'shared_masters':1_000_000_000,
    'shared_followers':1_000_000_000, 'array_masters':1_000_000_000,
}
FIELDS = set(LIMITS) | {'version','policy','status','reason','changed_parts','source_sha256','prepared_sha256'}


def valid_final_preparation(value, source_sha256):
    if not isinstance(value,dict) or set(value) != FIELDS:
        return False
    if type(value['version']) is not int or value['version'] != 1 or value['policy'] != 'closed-local-final-flag-v1':
        return False
    for key,limit in LIMITS.items():
        if type(value[key]) is not int or not 0 <= value[key] <= limit:
            return False
    if not isinstance(value['changed_parts'],list) or not isinstance(value['reason'],str):
        return False
    if value['status'] in ['not_applicable','rejected']:
        if value['changed_parts'] or value['source_sha256'] is not None or value['prepared_sha256'] is not None:
            return False
        if not value['reason'] or len(value['reason']) > 4096:
            return False
        return value['status'] != 'not_applicable' or value['reason'] == 'no_true_final_flag'
    if value['status'] != 'cleared_private_final' or value['reason'] != 'closed_local_formula_package':
        return False
    if value['changed_parts'] != ['docProps/custom.xml'] or value['source_sha256'] != source_sha256:
        return False
    for key in ['source_sha256','prepared_sha256']:
        if not isinstance(value[key],str) or not re.fullmatch('[0-9a-f]{64}',value[key]):
            return False
    if value['source_sha256'] == value['prepared_sha256']:
        return False
    if value['package_parts'] < 6 or value['inspected_metadata_parts'] < 6 or value['inspected_metadata_bytes'] <= 0:
        return False
    if value['inspected_worksheet_parts'] <= 0 or value['inspected_worksheet_bytes'] <= 0:
        return False
    if sum(value[key] for key in ['shared_masters','shared_followers','array_masters']) > value['cell_formulas']:
        return False
    return True


def matches_marked_final_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if not matches_direct_chart_sheet_native_method(record,receipt,report,
            binary_sha256=binary_sha256,capture_policy=capture_policy):
        return False
    preparation = report.get('capture_preparation')
    if not isinstance(preparation,dict):
        return False
    for lane,key in [('O','original_sha256'),('SD','candidate_sha256')]:
        item = preparation.get(lane)
        if not isinstance(item,dict) or not valid_final_preparation(item.get('marked_final_preparation'),record.get(key)):
            return False
        if item['marked_final_preparation']['status'] == 'cleared_private_final':
            # This model allows only builtin literal names and pure functions.
            # Alias renaming, legacy shared headers and COD/CODPREM XLL calls
            # cannot be silently chained onto this claimed closed preparation.
            aliases = item.get('unused_print_alias_preparation',{})
            if aliases.get('status') != 'not_applicable' or aliases.get('reason') != 'no_plain_reserved_alias':
                return False
            if item.get('legacy_shared_revision_headers_unlinked',False) is not False:
                return False
            if item.get('xll_error_hint_preparation',{}).get('cleared_hints') != 0:
                return False
    return True
