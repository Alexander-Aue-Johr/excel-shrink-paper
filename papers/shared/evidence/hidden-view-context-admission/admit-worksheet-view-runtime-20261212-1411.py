"""Admit an explicit observation context without replacing stored-default coverage."""
import json
from pathlib import Path
import time

import native_method_v147 as parent
from worksheet_view_full_workflow_evidence_v2 import verify_workflow
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent


def document(name):
    path = BASE / name
    return path, json.loads(path.read_bytes())


def main():
    output = BASE / 'runtime-worksheet-view-v148-admission-20261212-1411.json'
    assert not output.exists()
    parent.verify_admission()
    stage_path, stage = document('worksheet-view-runtime-candidate-20261212-1388.json')
    workflow_path, workflow = document('worksheet-view-full-workflow-proof-20261212-1407.json')
    controls_path, controls = document('worksheet-view-workflow-controls-20261212-1409.json')
    contexts_path, contexts = document('worksheet-view-context-controls-20261212-1410.json')
    package_path, package = document('worksheet-view-complete-private-audit-20261212-1404.json')
    alias_path = BASE / 'shared-local-combined-alias-audit-20261212-1322.json'
    footprint_path, footprint = document('worksheet-view-package-qualification-20261212-1400.json')
    counter_path, counter = document('worksheet-view-counterpackage-qualification-20261212-1401.json')
    assert len(controls['passed']) == 5 and len(controls['rejected']) == 64
    assert len(controls['negative_source_returns_rejected']) == 20
    assert len(contexts['accepted']) == 3 and len(contexts['rejected']) == 198
    assert len(footprint['passed']) == 6 and len(footprint['rejected']) == 78
    assert len(counter['rejected']) == 4 and len(package['records']) == 66
    manifest_path = Path(stage['source_manifest'])
    manifest = json.loads(manifest_path.read_bytes())
    assert len(manifest) == 665 and len(stage['files']) == 258
    assert digest(manifest_path) == stage['source_manifest_sha256']
    assert all(digest(Path(stage['source']) / name) == sha for name, sha in manifest.items())
    assert all(digest(Path(stage['runtime']) / name) == sha for name, sha in stage['files'].items())
    paths = [Path(__file__), stage_path, workflow_path, controls_path, contexts_path,
             package_path, alias_path, footprint_path, counter_path,
             BASE / 'worksheet-view-gate-branch-20261212-1407.json']
    for proof in [workflow, controls, contexts, package]:
        for path, sha in proof['bindings'].items():
            assert digest(path) == sha
            paths.append(Path(path))
    branch = json.loads((BASE / 'worksheet-view-gate-branch-20261212-1407.json').read_bytes())
    for name, row in branch['files'].items():
        path = BASE / 'worksheet_view_gates_v1' / name
        assert digest(path) == row['sha256']
        paths.append(path)
    for name in ['shared_string_native_evidence_v3.py', 'worksheet_view_native_evidence_v1.py',
                 'worksheet_view_native_evidence_v2.py', 'worksheet_view_package_evidence_v1.py',
                 'worksheet_view_full_workflow_evidence_v2.py', 'notice_native_evidence.py',
                 'pivot_selection_native_evidence_v3.py', 'duplicate_sheet_id_evidence_v3.py',
                 'formula_reference_notice_evidence.py', 'chart_dependency_native_evidence_v2.py',
                 'shared_local_alias_evidence_v1.py', 'shared_string_append_proof.py',
                 'external_range_notice_native_method_gate.py']:
        paths.append(BASE / name)
    receipts, records = {}, []
    for row in workflow['records']:
        path = Path(row['qualification'])
        assert digest(path) == row['qualification_sha256']
        qualification = json.loads(path.read_bytes())
        assert verify_workflow(qualification, stage_path, package_path, alias_path)
        adapter = qualification['opening_workflow']
        for field in ['source_native_receipt', 'source_retention_receipt']:
            receipt_path = Path(adapter[field])
            assert digest(receipt_path) == adapter[field + '_sha256']
            receipt = json.loads(receipt_path.read_bytes())
            assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
            receipts[str(receipt_path)] = digest(receipt_path)
        paths.append(path)
        records.append(dict(row))
    assert len(receipts) == 10
    result = {'at': time.time(), 'status': 'qualified_for_local_explicit_observation_views',
              'runtime_asset_revision': 148, 'baseline_admission_sha256': digest(parent.ADMISSION),
              'runtime': stage['runtime'], 'binary_sha256': stage['binary_sha256'],
              'capture_policy': parent.POLICY, 'stage_manifest': str(stage_path),
              'stage_manifest_sha256': digest(stage_path), 'source_manifest': str(manifest_path),
              'source_manifest_sha256': digest(manifest_path), 'records': records,
              'package_audit': str(package_path), 'alias_package_audit': str(alias_path),
              'closed_native_retention_receipts': receipts,
              'bindings': {str(path): digest(path) for path in paths},
              'scope': 'One explicitly named ordinary hidden/veryHidden worksheet in both owned private copies. Raw corpus identities remain separate from opening-input identities. A matching observation_context is required in any eligible view record. Default-view coverage is not cleared by an explicit view. Opening-source compositions remain restricted to separately audited inputs. No capture waiver, producer change, corpus credit, human review or Atlas import from admission alone.'}
    with output.open('x') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({'admission': str(output), 'sha256': digest(output),
                      'binary_sha256': stage['binary_sha256'], 'qualified_records': len(records)}))


if __name__ == '__main__':
    main()
