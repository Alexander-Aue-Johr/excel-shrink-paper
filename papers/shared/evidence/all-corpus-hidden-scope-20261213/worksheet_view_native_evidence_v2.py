"""Bind raw corpus identities to a separately verified opening-input context.

Existing opening gates continue to inspect the bytes actually given to Excel.
The returned opening record must never replace the raw corpus coverage record.
"""
import json
from pathlib import Path

from external_range_notice_native_method_gate import command_argument
from worksheet_view_package_evidence_v1 import digest, require, verify_input

VIEW_FIELDS = {'version', 'policy', 'request_sha256', 'worksheet', 'worksheet_index',
               'stored_visibility', 'displayed_visibility', 'original', 'default', 'scope'}
INPUT_FIELDS = {'source_sha256', 'prepared_sha256', 'workbook_xml_before_sha256',
                'workbook_xml_after_sha256', 'worksheet_part', 'worksheet_relationship_id',
                'preserved_member_payloads', 'changed_parts'}
REQUEST_FIELDS = {'version', 'worksheet', 'original_sha256', 'default_sha256', 'stored_visibility'}


def opening_input_record(record, native_receipt, report):
    """Check real source files and the view footprint before deriving input hashes."""
    require('raw_input_identity' not in record, 'Opening identity was supplied as a raw corpus record')
    root = Path(record['report']).parent.parent
    command = native_receipt['command']
    sources = {}
    for role, flag in [('original', '-Original'), ('candidate', '-Default')]:
        value = command_argument(command, flag)
        require(value is not None, 'Missing or duplicate raw input argument')
        source = Path(value)
        require(source.is_file() and not source.is_symlink() and not source.is_junction(),
                'Raw input is not an ordinary file')
        require(digest(source) == record[role + '_sha256'], 'Raw input identity differs')
        sources[role] = source
    require(report['workbook_inventory']['original_sha256'] == record['original_sha256'],
            'Workbook inventory lost raw source identity')
    request_path = command_argument(command, '-WorksheetView')
    view = report.get('observation_view')
    opening = dict(record)
    if view is None:
        require(request_path is None and '-WorksheetView' not in command,
                'View request is not declared in the report')
        return opening, None
    require(isinstance(view, dict) and set(view) == VIEW_FIELDS, 'Incomplete view contract')
    require(type(view['version']) is int and view['version'] == 1
            and view['policy'] == 'explicit-hidden-worksheet-view-v1', 'Unknown view policy')
    require(view['displayed_visibility'] == 'visible' and isinstance(view['scope'], str)
            and view['scope'], 'Invalid displayed view')
    require(request_path is not None, 'Declared view has no native request')
    request_path = Path(request_path)
    require(request_path.is_file() and not request_path.is_symlink() and not request_path.is_junction(),
            'View request is not an ordinary file')
    require(request_path.stat().st_size <= 64 * 1024, 'View request exceeds budget')
    require(digest(request_path) == view['request_sha256'], 'View request hash differs')
    request = json.loads(request_path.read_bytes())
    require(isinstance(request, dict) and set(request) == REQUEST_FIELDS,
            'Unexpected view request fields')
    require(type(request['version']) is int and request['version'] == 1, 'Unknown request version')
    require(request['worksheet'] == view['worksheet']
            and request['stored_visibility'] == view['stored_visibility']
            and request['original_sha256'] == record['original_sha256']
            and request['default_sha256'] == record['candidate_sha256'], 'Request/source context differs')
    proofs = {}
    for role, field, filename in [('original', 'original', 'original.before-save.xlsx'),
                                  ('candidate', 'default', 'default.before-save.xlsx')]:
        evidence = view[field]
        require(isinstance(evidence, dict) and set(evidence) == INPUT_FIELDS,
                'Unexpected view input fields')
        prepared = root / 'comparison' / filename
        require(prepared.is_file() and not prepared.is_symlink() and not prepared.is_junction(),
                'Prepared input is not an ordinary file')
        require(evidence['source_sha256'] == record[role + '_sha256'], 'View source binding differs')
        proofs[role] = verify_input(sources[role], prepared, evidence,
                                   worksheet=view['worksheet'], visibility=view['stored_visibility'],
                                   index=view['worksheet_index'])
        opening[role + '_sha256'] = evidence['prepared_sha256']
    for lane in ['O', 'SD']:
        inventory = report['native_worksheet_inventories'][lane]['inventory']
        require(inventory.get('complete') is True, 'Incomplete native worksheet inventory')
        selected = [item for item in inventory['items'] if item.get('name') == view['worksheet']]
        require(len(selected) == 1 and selected[0].get('visibility') == 'Visible',
                'Requested view is not uniquely visible in Excel')
        position = selected[0].get('position')
        require(type(position) is int and position + 1 == view['worksheet_index'],
                'Native worksheet order differs')
    opening['raw_input_identity'] = {key: record[key] for key in ['original_sha256', 'candidate_sha256']}
    return opening, {'policy': view['policy'], 'worksheet': view['worksheet'],
                     'request_sha256': view['request_sha256'], 'inputs': proofs,
                     'scope': 'Explicit observation-view inputs; raw corpus identities remain in the outer record.'}
