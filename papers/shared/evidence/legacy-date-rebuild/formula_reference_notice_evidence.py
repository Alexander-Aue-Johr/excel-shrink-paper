"""Bind optional recalculation acknowledgements to immutable native session files."""

import json
from pathlib import Path

from notice_native_evidence import document_reference, opening_notice_evidence, verify_receipt_sources


POLICY = 'owned-single-ok-formula-reference-notice-v1'


def recalculation_notice_evidence(root, record, stage_path):
    opening = opening_notice_evidence(root, record, stage_path)
    lanes = {}
    for lane, evidence in opening['lanes'].items():
        session = Path(evidence['session_directory'])
        notice_path = session / 'acknowledged-formula-reference-notice.json'
        action_path = session / 'formula_reference_notice-action.json'
        if notice_path.exists() != action_path.exists():
            raise ValueError('Incomplete formula-reference acknowledgement evidence')
        recalculation = None
        if notice_path.exists():
            commands = []
            for path in (session / 'commands/one').glob('*.json'):
                value = json.loads(path.read_bytes())
                if value.get('request', {}).get('kind') == 'recalculate':
                    commands.append(path)
            if len(commands) != 1:
                raise ValueError('Expected exactly one completed recalculation command')
            command = commands[0]
            recalculation = {
                'command': document_reference(command),
                'dispatched': document_reference(session / 'dispatched/one' / command.name),
                'response': document_reference(session / 'responses/one' / command.name),
            }
        lanes[lane] = {
            'session_directory': str(session),
            'notice': document_reference(notice_path) if notice_path.exists() else None,
            'action': document_reference(action_path) if action_path.exists() else None,
            'recalculation': recalculation,
        }
    return dict(version=1, policy=POLICY,
                runtime_assets_sha256=opening['runtime_assets_sha256'], lanes=lanes)


def verify_formula_notice_sources(record, receipt, stage_path):
    verify_receipt_sources(record, receipt, stage_path)
    root = Path(record['report']).parent.parent
    actual = recalculation_notice_evidence(root, record, stage_path)
    # Python equality treats False and 0 as equal; provenance must retain JSON types.
    if json.dumps(receipt.get('recalculation_notice_evidence'), sort_keys=True) != json.dumps(actual, sort_keys=True):
        raise ValueError('Recalculation notice differs from the native source files')
    return True
