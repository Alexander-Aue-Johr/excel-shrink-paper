"""Qualify the scoped runtime106 experiment, without admitting it to production."""
import hashlib
import importlib.util
import json
from pathlib import Path

BASE = Path(__file__).parent
ROOT = Path('V:/deltasieve-work/post-icde2027/production-v106-worker1-batch0001-next3-20261204')
OUTPUT = BASE / 'color-scale-candidate-native-qualification-1821-20261204.json'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not OUTPUT.exists()
    spec = importlib.util.spec_from_file_location('archive', BASE / 'qualify-archive-evidence-20261201.py')
    archive = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    manifest_path = BASE / 'color-scale-extent-build-proof-1804-20261204.json'
    manifest = json.loads(manifest_path.read_bytes())
    baseline_path = Path('V:/deltasieve-work/post-icde2027/production-v97-worker1-batch0011-resume-20261204/case-037582/receipt.json')
    baseline = json.loads(baseline_path.read_bytes())
    records = []
    for path in sorted(ROOT.glob('case-*/receipt.json')):
        receipt = json.loads(path.read_bytes())
        assert receipt['corpus'] == 'diagnostic'
        for phase in ('native', 'retention'):
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
        assert set(receipt['binary_hashes'].values()) == {manifest['binary_sha256']}
        for role in ('original', 'sheetshrink'):
            assert sha(receipt[role]) == receipt[role + '_sha256']
        report_path = Path(receipt['retained_report'])
        archive.verify_bundle(report_path)
        report = json.loads(report_path.read_bytes())
        assert report['capture_policy'] == 'targeted-content-grid-v70'
        pair, = [comparison for comparison in report['comparisons']
                 if comparison['left'] == 'OR' and comparison['right'] == 'SDR']
        record = dict(name=receipt['name'], receipt=str(path), receipt_sha256=sha(path),
                      report=str(report_path), report_sha256=sha(report_path),
                      status=receipt['status'], elapsed_seconds=receipt['finished'] - receipt['started'],
                      capture_counts=receipt['capture_counts'], regions=len(pair['findings']),
                      pixel_pairs=sum(finding['pixels_compared'] for finding in pair['findings']),
                      color_scale_extents=[decision for check in report['conditional_formatting']
                                           for decision in check['decisions']
                                           if decision.get('color_scale_display_extent')])
        expected = 'completed_with_findings' if receipt['name'] == 'changed-extremum.xlsx' else 'completed_no_differences'
        assert receipt['status'] == expected
        if receipt['name'] == baseline['name']:
            assert all(receipt[field] == baseline[field] for field in ('original_sha256', 'sheetshrink_sha256'))
            assert receipt['capture_counts']['OR'] == receipt['capture_counts']['SDR'] == 73
            record.update(baseline_receipt_sha256=sha(baseline_path),
                          baseline_elapsed_seconds=baseline['finished'] - baseline['started'],
                          baseline_capture_counts=baseline['capture_counts'])
        records.append(record)
    assert len(records) == 3
    proof = dict(status='three_scoped_candidate_native_comparisons_qualified',
                 runtime_manifest_sha256=sha(manifest_path), records=records,
                 scope='Exact private inputs and one actual workbook only. Full bundles and jobs '
                       'are verified; independent pixel decoding and general-method '
                       'qualification remain required. No production release, corpus-coverage '
                       'promotion or researcher review.')
    OUTPUT.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({'status': proof['status'], 'proof_sha256': sha(OUTPUT)}))


if __name__ == '__main__':
    main()
