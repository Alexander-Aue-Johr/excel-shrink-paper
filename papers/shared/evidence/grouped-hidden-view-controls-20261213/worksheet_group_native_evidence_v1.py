"""Bind grouped observation inputs without changing admitted single-view gates."""
import json
from pathlib import Path

from external_range_notice_native_method_gate import command_argument
from worksheet_group_package_evidence_v1 import verify_input
from worksheet_view_package_evidence_v1 import digest, require

VIEW_FIELDS = {'version', 'policy', 'request_sha256', 'worksheets', 'capture_scope',
               'displayed_visibility', 'original', 'default', 'scope'}
INPUT_FIELDS = {'source_sha256', 'prepared_sha256', 'workbook_xml_before_sha256',
                'workbook_xml_after_sha256', 'worksheets', 'preserved_member_payloads',
                'changed_parts'}
REQUEST_FIELDS = {'version', 'worksheets', 'original_sha256', 'default_sha256'}
TARGET_FIELDS = {'name', 'stored_visibility', 'index'}
BINDING_FIELDS = {'name', 'index', 'worksheet_part', 'worksheet_relationship_id'}


def ordinary_file(value):
    path = Path(value)
    require(path.is_file() and not path.is_symlink() and not path.is_junction(),
            'Evidence input is not an ordinary file')
    return path


def opening_input_record(record, native_receipt, report):
    """Return separate opening identities only after checking actual preparation."""
    require('raw_input_identity' not in record, 'Raw corpus identity was already replaced')
    command = native_receipt['command']
    sources = {}
    for role, flag in [('original', '-Original'), ('candidate', '-Default')]:
        value = command_argument(command, flag)
        require(value is not None, 'Missing or duplicate raw input argument')
        source = ordinary_file(value)
        require(digest(source) == record[role + '_sha256'], 'Raw input identity differs')
        sources[role] = source
    require(report['workbook_inventory']['original_sha256'] == record['original_sha256'],
            'Workbook inventory lost raw source identity')
    view = report.get('observation_view')
    require(isinstance(view, dict) and set(view) == VIEW_FIELDS, 'Incomplete group view contract')
    require(type(view['version']) is int and view['version'] == 2
            and view['policy'] == 'explicit-hidden-worksheet-group-view-v2', 'Unknown group policy')
    require(view['displayed_visibility'] == 'visible'
            and view['capture_scope'] == 'requested_worksheets'
            and isinstance(view['scope'], str) and view['scope'], 'Invalid group scope')
    targets = view['worksheets']
    require(isinstance(targets, list) and 0 < len(targets) <= 512, 'Invalid group target count')
    require(all(isinstance(target, dict) and set(target) == TARGET_FIELDS for target in targets),
            'Invalid group target fields')
    names = [target['name'] for target in targets]
    require(all(isinstance(name, str) and name for name in names)
            and len(names) == len(set(names)), 'Ambiguous group names')
    request_value = command_argument(command, '-WorksheetView')
    require(request_value is not None, 'Group request missing from issued command')
    request_path = ordinary_file(request_value)
    require(request_path.stat().st_size <= 64 * 1024, 'Group request exceeds budget')
    require(digest(request_path) == view['request_sha256'], 'Group request hash differs')
    request = json.loads(request_path.read_bytes())
    require(isinstance(request, dict) and set(request) == REQUEST_FIELDS,
            'Unexpected group request fields')
    require(type(request['version']) is int and request['version'] == 2,
            'Unknown group request version')
    expected_targets = [{'name': target['name'], 'stored_visibility': target['stored_visibility']}
                        for target in targets]
    require(request['worksheets'] == expected_targets
            and request['original_sha256'] == record['original_sha256']
            and request['default_sha256'] == record['candidate_sha256'],
            'Group request/source context differs')
    root = Path(record['report']).parent.parent
    opening = dict(record)
    proofs = {}
    for role, field, filename in [('original', 'original', 'original.before-save.xlsx'),
                                  ('candidate', 'default', 'default.before-save.xlsx')]:
        evidence = view[field]
        require(isinstance(evidence, dict) and set(evidence) == INPUT_FIELDS,
                'Unexpected group input fields')
        require(isinstance(evidence['worksheets'], list)
                and all(isinstance(binding, dict) and set(binding) == BINDING_FIELDS
                        for binding in evidence['worksheets']), 'Unexpected group bindings')
        require(evidence['source_sha256'] == record[role + '_sha256'], 'Group source binding differs')
        prepared = ordinary_file(root / 'comparison' / filename)
        proofs[role] = verify_input(sources[role], prepared, evidence, worksheets=targets)
        opening[role + '_sha256'] = evidence['prepared_sha256']
    for lane in ('O', 'SD'):
        inventory = report['native_worksheet_inventories'][lane]['inventory']
        require(inventory.get('complete') is True, 'Incomplete native worksheet inventory')
        for target in targets:
            selected = [item for item in inventory['items'] if item.get('name') == target['name']]
            require(len(selected) == 1 and selected[0].get('visibility') == 'Visible',
                    'Group target is not uniquely visible in Excel')
            position = selected[0].get('position')
            require(type(position) is int and position + 1 == target['index'],
                    'Native group target order differs')
    opening['raw_input_identity'] = {
        key: record[key] for key in ('original_sha256', 'candidate_sha256')}
    return opening, {'policy': view['policy'], 'worksheets': targets,
                     'request_sha256': view['request_sha256'], 'inputs': proofs,
                     'scope': 'Declared grouped observation only; raw corpus identities remain separate.'}
