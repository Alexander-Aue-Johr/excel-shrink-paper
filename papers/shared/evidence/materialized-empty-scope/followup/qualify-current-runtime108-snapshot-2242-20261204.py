"""Qualify explicitly assigned empty-tail repeats against the complete producer inventory."""
import collections
import gzip
import importlib.util
import json
import time
from pathlib import Path
from producer_revision_evidence import digest

BASE = Path(__file__).parent
INVENTORY = BASE / 'all-corpus-validation-inventory-border-padding-staged-2057-20261204.jsonl.gz'
OUTPUT = BASE / 'qualified-current-runtime108-snapshot-2242-20261204.jsonl.gz'
PACKAGES = [
    'production-v108-worker1-batch0003-resume-20261204',
    'production-v108-worker1-batch0004-resume-20261204',
    'production-v108-worker1-batch0005-resume-20261204',
    'production-v108-worker1-batch0006-resume-20261204',
    'production-v108-worker1-declaration-retry-20261204',
    'production-v108-worker2-batch0001-resume-20261204',
    'production-v108-worker2-batch0002-resume-20261204',
]

def load(name, file):
    spec = importlib.util.spec_from_file_location(name, BASE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return list(map(json.loads, stream))

def main():
    assert not OUTPUT.exists()
    archive = load('archive', 'qualify-archive-evidence-20261201.py')
    import native_method_v108 as coverage
    coverage.verify_admission()
    gate = json.loads((BASE / 'native-method-v108-integration-controls-2106-20261204.json').read_bytes())
    assert digest(BASE / 'native_method_v108.py') == gate['helper_sha256']
    assert len(gate['native108_accepted']) == 4 and len(gate['legacy_accepted']) == 3
    allowed_admissions = {digest(BASE / name): BASE / name for name in (
        'runtime-png-partition-v94-admission-1011-20261203.json',
        'runtime-mixed-picture-note-v97-admission-1403-20261203.json',
        'runtime-color-scale-v106-admission-1864-20261204.json',
        'runtime-taskpane-fragment-v107-admission-1951-20261204.json',
        'runtime-column-v108-admission-2105-20261204.json')}
    current = {(row['corpus'], row['name']): row for row in rows(INVENTORY)}
    assert len(current) == 40600
    records, assignments = [], []
    counts = collections.Counter()
    for package in PACKAGES:
        summary_path = BASE / f'{package}-summary.json'
        summary = json.loads(summary_path.read_bytes())
        queue_path = BASE / f'{package}-queue.jsonl.gz'
        assert digest(queue_path) == summary['queue_sha256']
        admission_path = allowed_admissions[summary['runtime_admission_sha256']]
        admission = json.loads(admission_path.read_bytes())
        assert admission['status'] == 'qualified_for_local_production'
        assert digest(admission['qualification_proof']) == admission['qualification_proof_sha256']
        assert digest(BASE / f'run-{package}.py') == summary['launcher_template_sha256']
        assert summary['runtime_binary_sha256'] == admission['binary_sha256']
        queue = {row['queue_index']: row for row in rows(queue_path)}
        assert len(queue) == summary['total']
        for assigned in queue.values():
            target = current[(assigned['corpus'], assigned['name'])]
            for field in ['original_sha256', 'sheetshrink_sha256']:
                assert target[field] == assigned[field], (package, assigned['name'], field)
        assignments.append(dict(package=package, summary_sha256=digest(summary_path),
                                queue_sha256=digest(queue_path), assigned_count=len(queue)))
        root = Path(summary['physical_work_root'])
        frozen_receipts = sorted(root.glob('case-*/receipt.json'))
        assignments[-1]['closed_receipts_at_snapshot'] = len(frozen_receipts)
        for path in frozen_receipts:
            receipt = json.loads(path.read_bytes())
            assigned = queue[receipt['queue_index']]
            assert (receipt['corpus'], receipt['name']) == (assigned['corpus'], assigned['name'])
            if receipt['status'] not in ['completed_no_differences', 'completed_with_findings']:
                counts['failed_attempt_retained_separately'] += 1
                continue
            for phase in ['native', 'retention']:
                assert receipt[phase]['returncode'] == 0
                assert receipt[phase]['job_counters']['active_processes'] == 0
            assert set(receipt['binary_hashes'].values()) == {admission['binary_sha256']}
            target = current[(receipt['corpus'], receipt['name'])]
            for field in ['original', 'sheetshrink']:
                assert receipt[field + '_sha256'] == target[field + '_sha256']
                assert digest(target[field]) == target[field + '_sha256']
            report_path = Path(receipt['retained_report'])
            report, missing = archive.verify_bundle(report_path)
            assert report['capture_policy'] == admission['capture_policy']
            assert report['portable_report']['different_regions'] == receipt['differences']
            assert report['workbook_inventory']['original_sha256'] == target['original_sha256']
            record = dict(status='input_and_bundle_verified', verified_at=time.time(),
                          corpus=target['corpus'], name=target['name'], receipt=str(path),
                          receipt_sha256=digest(path), report=str(report_path),
                          report_sha256=digest(report_path), bundle_sha256=digest(report_path.parent/'bundle.json'),
                          original_sha256=target['original_sha256'], candidate_sha256=target['sheetshrink_sha256'],
                          capture_policy=report['capture_policy'], different_regions=receipt['differences'],
                          rebuilt_comparison_present=any(c.get('left') == 'OR' and c.get('right') == 'SDR' for c in report['comparisons']),
                          unavailable_xml_audits=missing, researcher_reviewed=False)
            if not record['rebuilt_comparison_present']:
                assert target['original_sha256'] == target['sheetshrink_sha256']
                assert report['state_decisions']['SDR']['status'] == 'skipped_identical_input'
                counts['native_original_rebuild_completed_identity_ledger_still_required'] += 1
            else:
                assert coverage.current_native_method(record)
                counts['qualified_paired_native_observation'] += 1
            records.append(record)
    with gzip.open(OUTPUT, 'xt', encoding='utf-8') as stream:
        for record in records:
            stream.write(json.dumps(record) + '\n')
    proof = dict(status='explicit_current_producer_repeats_snapshot_qualified', at=time.time(),
                 inventory=str(INVENTORY), inventory_sha256=digest(INVENTORY),
                 output=str(OUTPUT), output_sha256=digest(OUTPUT), counts=dict(counts), assignments=assignments,
                 method_helper_sha256=digest(BASE / 'native_method_v108.py'),
                 method_gate_proof_sha256=digest(BASE / 'native-method-v108-integration-controls-2106-20261204.json'),
                 scope='Exact assigned-input subset membership is checked against the full staged inventory. No source receipt or historical inventory is rewritten. Byte-identical native controls remain separate from paired pixel observations; missing/unstarted attempts remain open.')
    OUTPUT.with_name(OUTPUT.name.removesuffix('.jsonl.gz')+'-summary.json').write_text(json.dumps(proof, indent=2))
    print(json.dumps(proof))

if __name__ == '__main__':
    main()
