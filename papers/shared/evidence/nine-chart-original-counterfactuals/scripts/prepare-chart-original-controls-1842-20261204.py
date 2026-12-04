"""Prepare original-only counterfactuals for three unresolved chart workbooks."""
import gzip
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from native_attempt_inputs import validate_assignment

BASE = Path(__file__).parent
OLD = 'production-v97-worker1-batch0017-resume-20261204'
NEW = 'production-v97-worker1-batch0018-next6-20261204'
ROOT = Path('V:/deltasieve-work/post-icde2027') / NEW
INPUTS = Path('V:/deltasieve-work/post-icde2027/chart-original-controls-inputs-1842-20261204')
ACTUAL = Path('V:/deltasieve-work/post-icde2027/production-v97-worker2-batch0004-next6547-20261204')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not INPUTS.exists()
    INPUTS.mkdir()
    rows = []
    for case in [9517, 10294, 20335]:
        receipt_path = ACTUAL / f'case-{case:06d}' / 'receipt.json'
        receipt = json.loads(receipt_path.read_bytes())
        source = Path(receipt['original'])
        assert sha(source) == receipt['original_sha256']
        for repeat in range(2):
            copied = INPUTS / f'case-{case:06d}-source-copy-{repeat}.xlsx'
            shutil.copyfile(source, copied)
            with zipfile.ZipFile(copied, 'a') as archive:
                archive.comment = f'Private original-only chart control {case} {repeat}'.encode('ascii')
            with zipfile.ZipFile(source) as a, zipfile.ZipFile(copied) as b:
                assert a.namelist() == b.namelist()
                assert all(a.read(name) == b.read(name) for name in a.namelist())
            row = dict(queue_index=863000 + len(rows), corpus='diagnostic', name=receipt['name'],
                       original=str(source), original_sha256=sha(source),
                       sheetshrink=str(copied), sheetshrink_sha256=sha(copied),
                       diagnostic_provenance=dict(control_type='original_only_payload_identical_chart_control',
                           actual_receipt=str(receipt_path), actual_receipt_sha256=sha(receipt_path),
                           repeat=repeat, source_case=case,
                           scope='Both partners contain the original ZIP payload. Only the ZIP comment differs. '
                                 'No SheetShrink transformation, corpus credit or inferred researcher review.'))
            assert row['original_sha256'] != row['sheetshrink_sha256']
            validate_assignment(row)
            rows.append(row)
    summary = json.loads((BASE / (OLD + '-summary.json')).read_bytes())
    template = BASE / ('run-' + OLD + '.py')
    assert sha(template) == summary['launcher_template_sha256']
    launcher = BASE / ('run-' + NEW + '.py')
    queue = BASE / (NEW + '-queue.jsonl.gz')
    output = BASE / (NEW + '-summary.json')
    assert not any(path.exists() for path in (ROOT, launcher, queue, output))
    text = template.read_text(encoding='utf-8').replace(OLD, NEW)
    compile(text, str(launcher), 'exec')
    launcher.write_text(text, encoding='utf-8')
    with gzip.open(queue, 'xt', encoding='utf-8') as stream:
        for row in rows:
            stream.write(json.dumps(row) + '\n')
    summary.update(total=len(rows), corpora={'diagnostic': len(rows)}, queue_sha256=sha(queue),
                   launcher_template_sha256=sha(launcher), physical_work_root=str(ROOT),
                   original_path_link=str(Path('G:/deltasieve-work/post-icde2027') / NEW),
                   scope='Six original-only chart counterfactuals. Run only at a closed lane boundary; '
                         'the other lane may continue. Retain all raw findings and closed failed attempts.')
    output.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    ROOT.mkdir()
    print(json.dumps({'package': NEW, 'status': 'prepared_not_run', 'controls': len(rows)}))


if __name__ == '__main__':
    main()
