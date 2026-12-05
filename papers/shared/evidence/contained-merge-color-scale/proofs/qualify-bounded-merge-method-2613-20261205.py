"""Qualify the contained-merge runtime against native evidence and rejected workflows."""
import copy
import importlib.util
import json
from pathlib import Path
import time
from chart_warning_native_method_gate import matches_chart_warning_native_method
from producer_revision_evidence import digest
import native_method_v110 as previous

BASE = Path(__file__).parent
BUILD = BASE / 'bounded-merge-build-proof-2600-20261205.json'
PIXELS = BASE / 'bounded-merge-native-proof-2610-20261205.json'
OUTPUT = BASE / 'bounded-merge-method-qualification-2613-20261205.json'


def main():
    assert not OUTPUT.exists()
    baseline = previous.verify_admission()
    old_build = json.loads(Path(baseline['build_manifest']).read_bytes())
    build = json.loads(BUILD.read_bytes())
    assert build['build']['returncode'] == 0
    assert build['build']['job_counters']['active_processes'] == 0
    assert len(build['files']) == len(old_build['files']) == 233
    assert set(build['files']) == set(old_build['files'])
    assert [name for name in build['files'] if build['files'][name] != old_build['files'][name]] == ['deltasieve.exe']
    for name, identity in build['files'].items():
        assert digest(Path(build['runtime']) / name) == identity
    stage_path = Path(build['stage'])
    stage = json.loads(stage_path.read_bytes())
    assert digest(stage_path) == build['stage_sha256']
    for name, identity in stage['source_hashes'].items():
        assert digest(Path(stage['source']) / name) == identity
    tests_path = Path(build['tests'])
    tests = json.loads(tests_path.read_bytes())
    assert digest(tests_path) == build['tests_sha256']
    assert tests['stage_sha256'] == digest(stage_path)
    assert len(tests['results']) == 2
    assert all(result['returncode'] == 0 and result['job_counters']['active_processes'] == 0 for result in tests['results'])
    pixels = json.loads(PIXELS.read_bytes())
    assert pixels['status'] == 'five_native_controls_and_all11_retained_RGBA_pairs_verified'
    assert pixels['build_manifest_sha256'] == digest(BUILD)
    assert len(pixels['results']) == 5
    audit_receipt_path = Path('I:/deltasieve-work/post-icde2027/bounded-merge-native-audit-job-2611-20261205/current-v108-pixel-census.receipt.json')
    audit_receipt = json.loads(audit_receipt_path.read_bytes())
    assert audit_receipt['returncode'] == 0 and audit_receipt['job_counters']['active_processes'] == 0
    spec = importlib.util.spec_from_file_location('archive', BASE / 'qualify-archive-evidence-20261201.py')
    archive = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    bindings = {str(path):digest(path) for path in [BUILD, PIXELS, stage_path, tests_path, audit_receipt_path,
        BASE / 'chart_warning_native_method_gate.py', BASE / 'nist-selector-comparison-audit-2609-20261205.json']}
    records = []
    negatives = []
    for native in pixels['results']:
        receipt_path = Path(native['receipt'])
        receipt = json.loads(receipt_path.read_bytes())
        assert digest(receipt_path) == native['receipt_sha256']
        report_path = Path(native['report'])
        report, missing = archive.verify_bundle(report_path)
        assert not missing
        assert digest(report_path) == native['report_sha256']
        record = {
            'status':'input_and_bundle_verified', 'receipt':str(receipt_path),
            'receipt_sha256':digest(receipt_path), 'report':str(report_path),
            'report_sha256':digest(report_path), 'bundle_sha256':digest(report_path.parent / 'bundle.json'),
            'original_sha256':receipt['original_sha256'], 'candidate_sha256':receipt['sheetshrink_sha256'],
            'capture_policy':report['capture_policy'], 'different_regions':receipt['differences'],
            'unavailable_xml_audits':missing, 'researcher_reviewed':False,
            'rebuilt_comparison_present':True,
        }
        parameters = {'binary_sha256':build['binary_sha256'], 'capture_policy':'targeted-content-grid-v71'}
        assert matches_chart_warning_native_method(record, receipt, report, **parameters)
        for name in ['foreign_binary','mixed_binary','unclosed_native','failed_retention','wrong_original',
                     'wrong_candidate','incomplete','wrong_policy','wrong_strategy','incomplete_inventory',
                     'missing_preparation','missing_rebuilt_pair','missing_rebuilt_evidence']:
            bad_record, bad_receipt, bad_report = copy.deepcopy((record, receipt, report))
            if name == 'foreign_binary':
                bad_receipt['binary_hashes'] = {key:'0'*64 for key in receipt['binary_hashes']}
            elif name == 'mixed_binary':
                bad_receipt['binary_hashes']['foreign'] = '0'*64
            elif name == 'unclosed_native':
                bad_receipt['native']['job_counters']['active_processes'] = 1
            elif name == 'failed_retention':
                bad_receipt['retention']['returncode'] = 1
            elif name == 'wrong_original':
                bad_receipt['original_sha256'] = '0'*64
            elif name == 'wrong_candidate':
                bad_receipt['sheetshrink_sha256'] = '0'*64
            elif name == 'incomplete':
                bad_receipt['status'] = 'incomplete_requires_investigation'
            elif name == 'wrong_policy':
                bad_report['capture_policy'] = 'unknown'
            elif name == 'wrong_strategy':
                bad_report['execution_strategy'] = 'unknown'
            elif name == 'incomplete_inventory':
                bad_report['workbook_inventory']['complete'] = False
            elif name == 'missing_preparation':
                bad_report['capture_preparation'] = {}
            elif name == 'missing_rebuilt_pair':
                bad_report['comparisons'] = []
            else:
                bad_record['rebuilt_comparison_present'] = False
            assert not matches_chart_warning_native_method(bad_record, bad_receipt, bad_report, **parameters), name
            negatives.append({'case':native['index'], 'mutation':name})
        for path in [receipt_path, report_path, report_path.parent / 'bundle.json']:
            bindings[str(path)] = digest(path)
        records.append(record)
    assert len(records) == 5 and len(negatives) == 65
    proof = {
        'at':time.time(), 'status':'five_native_controls_and65_workflow_mutations_qualified',
        'binary_sha256':build['binary_sha256'], 'capture_policy':'targeted-content-grid-v71',
        'records':records, 'negative_controls_rejected':negatives, 'bindings':bindings,
        'baseline_admission_sha256':digest(previous.ADMISSION),
        'method_gate_sha256':digest(BASE / 'chart_warning_native_method_gate.py'),
        'runtime_file_count':233, 'runtime_asset_changes':['deltasieve.exe'],
        'researcher_reviewed':False,
        'scope':'Comparison runtime only. Source-contained merge footprint; unchanged native assets, profile helper, guards and pixel verdicts. Five private controls are not corpus completion or a stability qualification.'
    }
    OUTPUT.write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps({'status':proof['status'],'records':len(records),'rejected':len(negatives)}))


if __name__ == '__main__':
    main()
