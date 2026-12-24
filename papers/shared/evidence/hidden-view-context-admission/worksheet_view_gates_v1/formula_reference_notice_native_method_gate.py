"""Require the complete130 workflow and source-bound informational acknowledgements."""

from datetime import datetime
import json
from pathlib import PureWindowsPath

from .external_range_notice_native_method_gate import NOTICE_FIELDS, valid_document_reference
from .grouped_chart_native_method_gate import finite_number
from .legacy_date_hint_native_method_gate import matches_legacy_date_native_method


POLICY = 'owned-single-ok-formula-reference-notice-v1'
MESSAGE = (
    'Excel found a problem with one or more formula references in this worksheet. '
    'Check that the cell references, range names, defined names, and links to other '
    'workbooks in your formulas are all correct.'
)


def valid_formula_notice_lane(lane, evidence, receipt):
    if not isinstance(evidence, dict) or set(evidence) != {
        'session_directory', 'notice', 'action', 'recalculation',
    }:
        return False
    opening = receipt['opening_notice_evidence']['lanes'][lane]
    if evidence['session_directory'] != opening['session_directory']:
        return False
    session = PureWindowsPath(evidence['session_directory'])
    notice, action, recalculation = (evidence[k] for k in ['notice', 'action', 'recalculation'])
    if notice is None:
        return action is None and recalculation is None
    if (not valid_document_reference(notice, session / 'acknowledged-formula-reference-notice.json')
            or not valid_document_reference(action, session / 'formula_reference_notice-action.json')
            or json.dumps(notice['value'], sort_keys=True) != json.dumps(action['value'], sort_keys=True)):
        return False
    value = notice['value']
    if (set(value) != NOTICE_FIELDS or value['kind'] != 'formula_reference_notice'
            or value['action'] != 'acknowledge_information_only' or value['refresh_requested'] is not False):
        return False
    if not all(type(value[k]) is int and value[k] > 0 for k in ['pid', 'process_birth_unix_ms', 'handle']):
        return False
    names = value['names']
    if not isinstance(names, list) or len(names) != 1 or not isinstance(names[0], str):
        return False
    if ' '.join(names[0].split()) != MESSAGE:
        return False
    metrics = opening['metrics']['value']
    excel = [r for r in metrics['owned_process_resources'] if r.get('name') == 'EXCEL'][0]
    if value['pid'] != excel['pid'] or value['process_birth_unix_ms'] != excel['process_started_unix_ms']:
        return False
    try:
        observed = datetime.fromisoformat(value['observed_at'])
        timestamp = observed.timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return False
    native = receipt['native']
    if (observed.tzinfo is None or not native['started'] <= timestamp <= native['finished']
            or not value['process_birth_unix_ms'] <= timestamp * 1000 <= metrics['cleanup_started_unix_ms']):
        return False
    if not isinstance(recalculation, dict) or set(recalculation) != {'command', 'dispatched', 'response'}:
        return False
    command = recalculation['command']
    if not isinstance(command, dict) or not isinstance(command.get('path'), str):
        return False
    path = PureWindowsPath(command['path'])
    if path.parent != session / 'commands/one' or not valid_document_reference(command, path):
        return False
    dispatched, response = recalculation['dispatched'], recalculation['response']
    if (not valid_document_reference(dispatched, session / 'dispatched/one' / path.name)
            or not valid_document_reference(response, session / 'responses/one' / path.name)):
        return False
    request = command['value']
    if (request.get('kind') != 'diagnosis' or request.get('operation') != 'targeted'
            or not isinstance(request.get('id'), str) or request['id'] + '.json' != path.name
            or request.get('request', {}).get('kind') != 'recalculate'
            or request['request'].get('lane') != lane + 'R'):
        return False
    dispatched_ms = dispatched['value'].get('dispatched_unix_ms')
    if type(dispatched_ms) is not int or not excel['process_started_unix_ms'] <= dispatched_ms <= timestamp * 1000:
        return False
    result = response['value']
    return (result.get('ok') is True and result.get('saved') is True
            and finite_number(result.get('elapsed_ms')) and result['elapsed_ms'] >= 0)


def matches_formula_notice_native_method(record, receipt, report, **parameters):
    if not matches_legacy_date_native_method(record, receipt, report, **parameters):
        return False
    evidence = receipt.get('recalculation_notice_evidence')
    if not isinstance(evidence, dict) or set(evidence) != {'version', 'policy', 'runtime_assets_sha256', 'lanes'}:
        return False
    if (type(evidence['version']) is not int or evidence['version'] != 1 or evidence['policy'] != POLICY
            or evidence['runtime_assets_sha256'] != parameters['runtime_assets_sha256']):
        return False
    lanes = evidence['lanes']
    if not isinstance(lanes, dict) or set(lanes) != {'O', 'SD'}:
        return False
    return all(valid_formula_notice_lane(lane, lanes[lane], receipt) for lane in ['O', 'SD'])
