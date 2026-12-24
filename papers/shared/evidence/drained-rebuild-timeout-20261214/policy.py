"""Recognize only fully drained, source-bound native rebuild timeouts.

This never turns a timeout into successful validation or changes a workbook.
Unknown failures and uncertain process/profile ownership remain queue stops.
"""
import json
import math
from pathlib import Path

from native_resource_profile_recovery_v2 import live_process_birth_ms
from producer_revision_evidence import digest

ERROR = 'Excel command "recalculate" did not reply within 180 seconds'


def require_timeout_metadata(value):
    """Check the closed execution boundary independently from filesystem reads."""
    receipt = value['receipt']
    assert type(receipt['returncode']) is int and receipt['returncode'] == 1
    active = receipt['job_counters']['active_processes']
    assert type(active) is int and active == 0
    assert receipt['command'] == value['expected_command']
    telemetry = value['telemetry']
    assert telemetry['status'] == 'failed' and telemetry['error'] == ERROR
    operation = telemetry['current_operation']
    assert operation['kind'] == 'recalculate' and operation['lane'] in ('OR', 'SDR')
    assert sum(lane.get('captures_done', 0) or 0 for lane in telemetry['lanes']) == 0
    request = value['request']
    assert request['kind'] == 'recalculate' and request['lane'] == operation['lane']
    assert type(request['timeout_seconds']) is int and request['timeout_seconds'] == 180
    response = value['response']
    assert response.get('diagnostic_error') == {
        'code': 'DIAGNOSIS_FAILED', 'message': 'Targeted rebuild did not finish'}
    assert type(response['elapsed_ms']) in (int, float)
    assert math.isfinite(response['elapsed_ms']) and response['elapsed_ms'] >= 180000
    assert len(value['process_checks']) == 2
    assert all(check['exact_identity_absent'] is True for check in value['process_checks'])
    assert value['owned_profile_markers_remaining'] == []
    return True


def inspect_closed_rebuild_timeout(case, root, expected_command, profile_pool):
    """Read exact owned artifacts; refuse all ambiguity before returning evidence."""
    root = Path(root)
    binding_path = root / 'start-binding.json'
    binding = json.loads(binding_path.read_bytes())
    assert binding['case'] == case
    for role in ('original', 'candidate', 'request'):
        assert digest(Path(case[role])) == case[role + '_sha256']
    receipt_path = root / 'native-control.receipt.json'
    telemetry_path = root / 'comparison/telemetry.json'
    receipt = json.loads(receipt_path.read_bytes())
    telemetry = json.loads(telemetry_path.read_bytes())
    operation = telemetry['current_operation']
    assert operation['lane'] in ('OR', 'SDR')
    resident = 'O' if operation['lane'] == 'OR' else 'SD'
    sessions = list((root / 'comparison').glob('resident-' + resident + '-*/session'))
    assert len(sessions) == 1
    matches = []
    for path in (sessions[0] / 'commands/one').glob('targeted-*.json'):
        command = json.loads(path.read_bytes())
        request = command.get('request', {})
        if (request.get('kind'), request.get('lane')) == ('recalculate', operation['lane']):
            assert command['operation'] == 'targeted' and command['id'] == path.stem
            matches.append((path, request))
    assert len(matches) == 1
    command_path, request = matches[0]
    response_path = sessions[0] / 'responses/one' / command_path.name
    response = json.loads(response_path.read_bytes())
    process_checks = []
    for lane in telemetry['lanes']:
        if lane['id'] not in ('O', 'SD'):
            continue
        pid, birth = lane['pid'], lane['process_started_at']
        assert type(pid) is int and pid > 0 and type(birth) is int and birth > 0
        live_birth = live_process_birth_ms(pid)
        process_checks.append(dict(pid=pid, birth_ms=birth,
            exact_identity_absent=live_birth != birth, observed_birth_ms=live_birth))
    owned_markers = []
    for marker in Path(profile_pool).glob('slot-*/in-use'):
        lease = json.loads(marker.read_bytes())
        if Path(lease.get('session', '')).parent.parent == root / 'comparison':
            owned_markers.append(str(marker))
    value = dict(receipt=receipt, expected_command=expected_command,
        telemetry=telemetry, request=request, response=response,
        process_checks=process_checks, owned_profile_markers_remaining=owned_markers)
    require_timeout_metadata(value)
    assert not (root / 'retained/report.json').exists()
    paths = [binding_path, receipt_path, telemetry_path, command_path, response_path]
    return dict(case_id=case['id'], case=case, root=str(root),
        category='explicit_worksheet_view_rebuild_pending',
        reason='Native rebuild timed out before captures; exact owned execution drained.',
        metadata=value, artifacts={str(path): digest(path) for path in paths},
        policy_source_sha256=digest(Path(__file__)), coverage_credit=False,
        researcher_reviewed=False)


def verify_retained_timeout(value, case, root, expected_command, profile_pool):
    """Recheck a pending result on resume; never start its failed workspace again."""
    assert value['case'] == case and Path(value['root']) == Path(root)
    assert value['policy_source_sha256'] == digest(Path(__file__))
    assert value['coverage_credit'] is False
    assert all(digest(Path(path)) == identity for path, identity in value['artifacts'].items())
    fresh = inspect_closed_rebuild_timeout(case, root, expected_command, profile_pool)
    assert fresh['artifacts'] == value['artifacts']
    return True
