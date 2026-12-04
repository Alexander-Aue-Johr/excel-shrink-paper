"""Exercise the candidate method gate using real closed workflows and mutations."""
import copy
import hashlib
import json
from pathlib import Path
from column_native_method_gate import matches_column_native_method as matches_paired_native_method

BASE = Path(__file__).parent
OUTPUT = BASE / 'column-method-controls-2104-20261204.json'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def actual_records():
    sources = [BASE / 'column-native-qualification-2103-20261204.json']
    records = []
    for source in sources:
        for item in json.loads(source.read_bytes())['records']:
            receipt_path = Path(item['receipt'])
            assert digest(receipt_path) == item['receipt_sha256']
            receipt = json.loads(receipt_path.read_bytes())
            report_path = Path(receipt['retained_report'])
            bundle = json.loads((report_path.parent / 'bundle.json').read_bytes())
            assert digest(report_path) == bundle['report']['sha256']
            report = json.loads(report_path.read_bytes())
            record = {'status': 'input_and_bundle_verified', 'capture_policy': report['capture_policy'],
                      'original_sha256': receipt['original_sha256'],
                      'candidate_sha256': receipt['sheetshrink_sha256'],
                      'rebuilt_comparison_present': True}
            assert matches_paired_native_method(record, receipt, report, binary_sha256='972b5f3aa63ded4d4b5152b86d1f1d5959ac431543c207f098342c5002f32fa8', capture_policy='targeted-content-grid-v71')
            records.append((record, receipt, report))
    assert len(records) == 4
    return records, sources


def main():
    assert not OUTPUT.exists()
    records, sources = actual_records()
    mutations = [
        ('unverified_input', 'record', ['status'], 'unverified'),
        ('unknown_record_policy', 'record', ['capture_policy'], 'unknown'),
        ('unknown_report_policy', 'report', ['capture_policy'], 'unknown'),
        ('unknown_binary', 'receipt', ['binary_hashes'], {'native': 'unknown'}),
        ('mixed_binaries', 'receipt', ['binary_hashes'], {'native': next(iter(records[0][1]['binary_hashes'].values())), 'retention': 'unknown'}),
        ('missing_binary', 'receipt', ['binary_hashes'], {}),
        ('failed_attempt', 'receipt', ['status'], 'incomplete_requires_investigation'),
        ('native_error', 'receipt', ['native', 'returncode'], 1),
        ('retention_error', 'receipt', ['retention', 'returncode'], 1),
        ('native_descendant', 'receipt', ['native', 'job_counters', 'active_processes'], 1),
        ('retention_descendant', 'receipt', ['retention', 'job_counters', 'active_processes'], 1),
        ('original_identity', 'record', ['original_sha256'], 'unknown'),
        ('candidate_identity', 'record', ['candidate_sha256'], 'unknown'),
        ('incomplete_report', 'report', ['status'], 'running'),
        ('other_workflow', 'report', ['execution_strategy'], 'unknown'),
        ('incomplete_inventory', 'report', ['workbook_inventory', 'complete'], False),
        ('inventory_identity', 'report', ['workbook_inventory', 'original_sha256'], 'unknown'),
        ('missing_preparation', 'report', ['capture_preparation'], {}),
        ('nonboolean_preparation', 'report', ['capture_preparation', 'O', 'legacy_shared_revision_headers_unlinked'], 'true'),
        ('no_rebuilt_declaration', 'record', ['rebuilt_comparison_present'], False),
        ('no_rebuilt_comparison', 'report', ['comparisons'], []),
        ('raw_partner_only', 'report', ['comparisons'], [{'left': 'O', 'right': 'SD'}]),
        ('missing_column_proof_inventory', 'report', ['column_override_checks'], None),
        ('wrong_column_pair', 'report', ['column_override_checks',0,'left'], 'SDR'),
        ('wrong_height_index', 'report', ['column_override_checks',0,'checks',0,'native_height_check_index'], 999),
        ('missing_native_height_completion', 'report', ['height_checks',0,'complete'], False),
        ('different_native_height', 'report', ['height_checks',0,'differences'], [{'row':20}]),
        ('malformed_native_height_spans', 'report', ['height_checks',0,'checked_spans'], [[1]]),
        ('missing_retained_bands', 'report', ['column_override_checks',0,'checks',0,'retained_row_spans'], []),
        ('uncaptured_inherited_text_row', 'report', ['column_override_checks',0,'checks',0,'inherited_alignment_rows'], [1000]),
        ('uncompared_band_image', 'report', ['comparisons',0,'findings',0,'pixels_compared'], False),
        ('missing_band_image', 'report', ['comparisons',0,'findings',0,'left_png'], None),
        ('incomplete_band_capture_ranges', 'report', ['comparisons',0,'findings'], records[0][2]['comparisons'][0]['findings'][1:]),
        ('wrong_metadata_area_count_type', 'report', ['column_override_checks',0,'checks',0,'metadata_application_areas'], [True,384]),

    ]
    rejected = []
    for label, target, keys, value in mutations:
        record, receipt, report = copy.deepcopy(records[0])
        container = {'record': record, 'receipt': receipt, 'report': report}[target]
        for key in keys[:-1]:
            container = container[key]
        container[keys[-1]] = value
        assert not matches_paired_native_method(record, receipt, report, binary_sha256='972b5f3aa63ded4d4b5152b86d1f1d5959ac431543c207f098342c5002f32fa8', capture_policy='targeted-content-grid-v71'), label
        rejected.append(label)
    proof = {'status': 'four_actual_positive_and_thirty_four_negative_method_controls_passed',
             'positive_controls': len(records), 'negative_controls_rejected': rejected,
             'helper_sha256': digest(BASE / 'column_native_method_gate.py'),
             'base_helper_sha256': digest(BASE / 'paired_native_method_gate.py'),
             'test_script_sha256': digest(Path(__file__)),
             'bindings': {str(source): digest(source) for source in sources},
             'scope': 'Pure method controls only. They do not bind cohort membership, admit a runtime or rewrite raw observations.'}
    OUTPUT.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({'status': proof['status']}))


if __name__ == '__main__':
    main()
