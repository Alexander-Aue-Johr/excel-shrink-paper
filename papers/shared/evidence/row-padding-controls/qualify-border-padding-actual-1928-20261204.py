"""Qualify three private row-padding controls without adding corpus coverage."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import native_method_v106

BASE = Path(__file__).parent
PACKAGE = 'production-v106-worker1-batch0009-next1-20261204'
OUT = BASE / 'border-padding-actual-native-qualification-1928-20261204.json'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not OUT.exists()
    native_method_v106.verify_admission()
    summary_path = BASE / (PACKAGE+'-summary.json')
    summary = json.loads(summary_path.read_bytes())
    queue_path = BASE / (PACKAGE+'-queue.jsonl.gz')
    assert digest(queue_path) == summary['queue_sha256']
    with gzip.open(queue_path,'rt',encoding='utf-8') as stream:
        assignments = list(map(json.loads,stream))
    spec = importlib.util.spec_from_file_location('archive_gate', BASE/'qualify-archive-evidence-20261201.py')
    archive = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    records = []
    root = Path(summary['physical_work_root'])
    for assignment in assignments:
        receipt_path = root/f"case-{assignment['queue_index']:06d}"/'receipt.json'
        receipt = json.loads(receipt_path.read_bytes())
        for role in ('original','sheetshrink'):
            assert digest(Path(assignment[role])) == assignment[role+'_sha256'] == receipt[role+'_sha256']
        assert set(receipt['binary_hashes'].values()) == {summary['runtime_binary_sha256']}
        for phase in ('native','retention'):
            assert receipt[phase]['returncode'] == 0
            assert receipt[phase]['job_counters']['active_processes'] == 0
        report_path = Path(receipt['retained_report'])
        report, missing = archive.verify_bundle(report_path)
        assert report['capture_policy'] == 'targeted-content-grid-v70'
        assert report['execution_strategy'] == 'paired-inplace-rebuild-v1'
        checks = report['height_checks']
        assert len(checks) == 19 and all(c['complete'] for c in checks)
        records.append(dict(variant=assignment['diagnostic_provenance']['control_type'],
                            receipt=str(receipt_path), receipt_sha256=digest(receipt_path),
                            report=str(report_path), report_sha256=digest(report_path),
                            status=receipt['status'], differences=receipt['differences'],
                            capture_counts=report['capture_counts'], height_checks=checks,
                            unavailable_xml_audits=missing, researcher_reviewed=False))
    assert len(records) == 1
    actual = records[0]
    assert actual['status'] == 'completed_no_differences' and actual['differences'] == 0
    assert all(not c['differences'] for c in actual['height_checks'])
    proof = dict(status='actual_border_padding_producer_native_qualified', records=records,
                 summary_sha256=digest(summary_path), queue_sha256=digest(queue_path),
                 source_preparation=str(Path(assignments[0]['sheetshrink']).parent/'preparation.json'),
                 scope='Actual producer1919 output against original, with19 completed unchanged native height checks and no image differences. Independent image decoding remains separate. No automatic corpus-wide or researcher-review claim.')
    OUT.write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps([dict(variant=r['variant'],status=r['status'],differences=r['differences']) for r in records]))


if __name__ == '__main__':
    main()
