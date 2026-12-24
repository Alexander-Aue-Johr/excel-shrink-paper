"""Require asset-bound, owned informational acknowledgements and a full comparison."""

from datetime import datetime
from pathlib import PureWindowsPath
import re

from .grouped_chart_native_method_gate import finite_number
from .marked_final_native_method_gate import matches_marked_final_native_method


POLICY = 'owned-single-ok-external-range-notice-v1'
MESSAGE = (
    'This workbook contains one or more external data ranges for which sorting, '
    'filtering, and layout changes to columns are no longer being retained. '
    'To start retaining these changes, click OK, and then on the Data tab, '
    'in the Connections group, click Refresh All.'
)
NOTICE_FIELDS = {
    'kind', 'action', 'refresh_requested', 'pid', 'process_birth_unix_ms',
    'handle', 'names', 'observed_at',
}


def command_argument(command, flag):
    """Duplicate switches or incomplete command arrays cannot identify a run."""
    if not isinstance(command, list) or not all(isinstance(item, str) for item in command):
        return None
    if command.count(flag) != 1:
        return None
    index = command.index(flag)
    return command[index + 1] if index + 1 < len(command) else None


def same_path(value, expected):
    return isinstance(value, str) and PureWindowsPath(value) == PureWindowsPath(expected)


def valid_document_reference(reference, expected):
    return (
        isinstance(reference, dict)
        and set(reference) == {'path', 'sha256', 'value'}
        and same_path(reference['path'], expected)
        and isinstance(reference['sha256'], str)
        and re.fullmatch('[0-9a-f]{64}', reference['sha256']) is not None
        and isinstance(reference['value'], dict)
    )


def valid_notice(notice, excel, native, cleanup_started_ms):
    if not isinstance(notice, dict) or set(notice) != NOTICE_FIELDS:
        return False
    if (notice['kind'] != 'external_range_layout_notice'
            or notice['action'] != 'acknowledge_information_only'
            or notice['refresh_requested'] is not False):
        return False
    for field in ['pid', 'process_birth_unix_ms', 'handle']:
        if type(notice[field]) is not int or notice[field] <= 0:
            return False
    if (notice['pid'] != excel['pid']
            or notice['process_birth_unix_ms'] != excel['process_started_unix_ms']):
        return False
    names = notice['names']
    if not isinstance(names, list) or len(names) != 1 or not isinstance(names[0], str):
        return False
    if ' '.join(names[0].split()) != MESSAGE:
        return False
    if not isinstance(notice['observed_at'], str):
        return False
    try:
        observed = datetime.fromisoformat(notice['observed_at'])
        timestamp = observed.timestamp()
    except (ValueError, OverflowError, OSError):
        return False
    return (
        observed.tzinfo is not None
        and native['started'] <= timestamp <= native['finished']
        and excel['process_started_unix_ms'] <= timestamp * 1000 <= cleanup_started_ms
    )


def valid_lane(lane, evidence, record, report, native, comparison_root):
    if not isinstance(evidence, dict) or set(evidence) != {
        'source_sha256', 'session_directory', 'metrics', 'notice',
    }:
        return False
    key = 'original_sha256' if lane == 'O' else 'candidate_sha256'
    if evidence['source_sha256'] != record.get(key):
        return False
    session = evidence['session_directory']
    if not isinstance(session, str):
        return False
    session = PureWindowsPath(session)
    pattern = r'resident-' + lane + r'-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
    if (session.name != 'session' or session.parent.parent != comparison_root
            or re.fullmatch(pattern, session.parent.name) is None):
        return False
    if not valid_document_reference(evidence['metrics'], session / 'metrics.json'):
        return False
    metrics = evidence['metrics']['value']
    if metrics.get('status') != 'complete' or metrics.get('profile_job_exit_confirmed') is not True:
        return False
    cleanup = [metrics.get(key) for key in [
        'cleanup_started_unix_ms', 'cleanup_job_released_unix_ms', 'cleanup_completed_unix_ms',
    ]]
    if not all(type(value) is int for value in cleanup):
        return False
    if not native['started'] * 1000 <= cleanup[0] <= cleanup[1] <= cleanup[2] <= native['finished'] * 1000:
        return False
    resources = metrics.get('owned_process_resources')
    if not isinstance(resources, list) or not all(isinstance(item, dict) for item in resources):
        return False
    excel = [item for item in resources if item.get('name') == 'EXCEL']
    if len(excel) != 1:
        return False
    excel = excel[0]
    pid, birth = excel.get('pid'), excel.get('process_started_unix_ms')
    if type(pid) is not int or type(birth) is not int or pid <= 0:
        return False
    if not native['started'] * 1000 <= birth <= cleanup[0]:
        return False
    if any(type(report['excel_pids'].get(key)) is not int or report['excel_pids'][key] != pid
           for key in [lane, lane + 'R']):
        return False
    notice = evidence['notice']
    if notice is None:
        return True
    if not valid_document_reference(notice, session / 'acknowledged-external-range-notice.json'):
        return False
    return valid_notice(notice['value'], excel, native, cleanup[0])


def matches_notice_native_method(record, receipt, report, *, binary_sha256,
                                 capture_policy, runtime_assets_sha256, runtime_root):
    if not matches_marked_final_native_method(
        record, receipt, report, binary_sha256=binary_sha256, capture_policy=capture_policy,
    ):
        return False
    native = receipt.get('native', {})
    if not all(finite_number(native.get(key)) for key in ['started', 'finished']):
        return False
    runtime = PureWindowsPath(runtime_root)
    command = native.get('command')
    if not same_path(command_argument(command, '-Binary'), runtime / 'deltasieve.exe'):
        return False
    if not same_path(command_argument(command, '-File'), runtime / 'office-capture/run-targeted-comparison.ps1'):
        return False
    output = command_argument(command, '-Output')
    if not output or not PureWindowsPath(output).is_absolute():
        return False
    retainer = receipt.get('retention', {}).get('command')
    if not isinstance(retainer, list) or len(retainer) != 4:
        return False
    if not same_path(retainer[0], runtime / 'deltasieve.exe') or retainer[1] != 'retain-comparison':
        return False
    if not same_path(retainer[2], output):
        return False
    evidence = receipt.get('opening_notice_evidence')
    if not isinstance(evidence, dict) or set(evidence) != {'version', 'policy', 'runtime_assets_sha256', 'lanes'}:
        return False
    if (type(evidence['version']) is not int or evidence['version'] != 1
            or evidence['policy'] != POLICY
            or evidence['runtime_assets_sha256'] != runtime_assets_sha256):
        return False
    lanes = evidence['lanes']
    if not isinstance(lanes, dict) or set(lanes) != {'O', 'SD'}:
        return False
    return all(valid_lane(lane, lanes[lane], record, report, native, PureWindowsPath(output))
               for lane in ['O', 'SD'])
