"""Bind notice eligibility to the unchanged, closed native source files."""

import hashlib
import json
from pathlib import Path

from external_range_notice_native_method_gate import command_argument, same_path


def document_reference(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink() or path.is_junction():
        raise ValueError(f'Native evidence is not an ordinary file: {path}')
    payload = path.read_bytes()
    return {
        'path': str(path),
        'sha256': hashlib.sha256(payload).hexdigest(),
        'value': json.loads(payload),
    }


def opening_notice_evidence(root, record, stage_path):
    """Keep raw observations; do not infer a verdict from the acknowledgement."""
    root = Path(root)
    lanes = {}
    for lane, role in [('O', 'original'), ('SD', 'candidate')]:
        sessions = list((root / 'comparison').glob('resident-' + lane + '-*/session'))
        if len(sessions) != 1:
            raise ValueError(f'Expected one native session for {lane}: {root}')
        session = sessions[0]
        if any(path.is_symlink() or path.is_junction() for path in [root, root / 'comparison', session.parent, session]):
            raise ValueError(f'Native session crosses a reparse point: {session}')
        if any((session / name).exists() for name in ['blocking-dialog.json', 'launcher-error.json']):
            raise ValueError(f'A supposedly completed session retains a blocker: {session}')
        notice_path = session / 'acknowledged-external-range-notice.json'
        lanes[lane] = {
            'source_sha256': record[role + '_sha256'],
            'session_directory': str(session),
            'metrics': document_reference(session / 'metrics.json'),
            'notice': document_reference(notice_path) if notice_path.exists() else None,
        }
    return {
        'version': 1,
        'policy': 'owned-single-ok-external-range-notice-v1',
        'runtime_assets_sha256': hashlib.sha256(Path(stage_path).read_bytes()).hexdigest(),
        'lanes': lanes,
    }


def verify_native_source_receipts(record, receipt):
    """An edited adapter cannot replace the actual command or raw input bytes."""
    root = Path(record['report']).parent.parent
    for phase, path in [
        ('native', root / 'native-control.receipt.json'),
        ('retention', root / 'retention/native-control.receipt.json'),
    ]:
        reference = document_reference(path)
        if (not same_path(receipt.get('source_' + phase + '_receipt'), path)
                or reference['sha256'] != receipt.get('source_' + phase + '_receipt_sha256')
                or reference['value'] != receipt.get(phase)):
            raise ValueError(f'Derived {phase} receipt differs from the native source: {root}')
    command = receipt['native']['command']
    if not same_path(command_argument(command, '-Output'), root / 'comparison'):
        raise ValueError('Native command points at another comparison')
    if not same_path(receipt['retention']['command'][3], root / 'retained'):
        raise ValueError('Retention command points at another bundle')
    for role, filename in [('original', 'original.before-save.xlsx'), ('candidate', 'default.before-save.xlsx')]:
        path = root / 'comparison' / filename
        with path.open('rb') as stream:
            identity = hashlib.file_digest(stream, 'sha256').hexdigest()
        if identity != record[role + '_sha256']:
            raise ValueError(f'Native workflow used another {role} input')
    return root


def verify_receipt_sources(record, receipt, stage_path):
    """Require both the complete workflow and its unchanged session observations."""
    root = verify_native_source_receipts(record, receipt)
    if receipt.get('opening_notice_evidence') != opening_notice_evidence(root, record, stage_path):
        raise ValueError('Notice/session evidence differs from its closed source files')
    return True
