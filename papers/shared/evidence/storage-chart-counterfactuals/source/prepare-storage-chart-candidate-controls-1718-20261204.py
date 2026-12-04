"""Prepare candidate-bound candidate-only repeats for the Storage Chart finding."""
import gzip
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from native_attempt_inputs import validate_assignment

BASE = Path(__file__).parent
OLD = 'production-v97-worker2-batch0003-next200-20261204'
NEW = 'production-v97-worker1-batch0008-next2-20261204'
ROOT = Path('V:/deltasieve-work/post-icde2027') / NEW
INPUTS = Path('V:/deltasieve-work/post-icde2027/storage-chart-candidate-controls-1718-20261204')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    receipt_path = Path('V:/deltasieve-work/post-icde2027/production-v97-worker2-batch0005-next300-20261204/case-002640/receipt.json')
    receipt = json.loads(receipt_path.read_bytes())
    assert receipt['status'] == 'completed_with_findings'
    for phase in ('native', 'retention'):
        assert receipt[phase]['returncode'] == 0 and receipt[phase]['job_counters']['active_processes'] == 0
    original = Path(receipt['sheetshrink'])
    assert sha(original) == receipt['sheetshrink_sha256']
    assert not INPUTS.exists() and not ROOT.exists()
    INPUTS.mkdir()
    assignments = []
    for index in (802641, 902641):
        candidate = INPUTS / f'original-copy-{index}.xlsx'
        shutil.copyfile(original, candidate)
        with zipfile.ZipFile(candidate, 'a') as archive:
            archive.comment = f'Independent current-source candidate-only Storage Chart control {index}'.encode()
        with zipfile.ZipFile(original) as before, zipfile.ZipFile(candidate) as after:
            assert before.namelist() == after.namelist()
            assert all(before.read(name) == after.read(name) for name in before.namelist())
        row = dict(queue_index=index, corpus='diagnostic', name=receipt['name'], original=str(original), original_sha256=receipt['sheetshrink_sha256'], sheetshrink=str(candidate), sheetshrink_sha256=sha(candidate), diagnostic_provenance=dict(control_type='candidate_only_payload_identical_conservative_chart_export', actual_receipt=str(receipt_path), actual_receipt_sha256=sha(receipt_path), scope='This current source only. Both partners contain the already transformed candidate; this is not an original-versus-transformed comparison or corpus coverage. Previous other-source image-pair association is not a transferred counterfactual.'))
        validate_assignment(row)
        assignments.append(row)
    summary_path = BASE / (OLD + '-summary.json')
    summary = json.loads(summary_path.read_bytes())
    source = BASE / ('run-' + OLD + '.py')
    assert sha(source) == summary['launcher_template_sha256']
    text = source.read_text(encoding='utf-8').replace(OLD, NEW)
    needle = "'-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600']"
    assert text.count(needle) == 1
    text = text.replace(needle, "'-OperationTimeoutSeconds', '180', '-CaptureIdleTimeoutSeconds', '600', '-ChartCaptureMode', 'conservative']")
    launcher = BASE / ('run-' + NEW + '.py')
    queue = BASE / (NEW + '-queue.jsonl.gz')
    output = BASE / (NEW + '-summary.json')
    assert not any(path.exists() for path in (launcher, queue, output))
    compile(text, str(launcher), 'exec')
    launcher.write_text(text, encoding='utf-8')
    with gzip.open(queue, 'xt', encoding='utf-8') as stream:
        for row in assignments:
            stream.write(json.dumps(row) + '\n')
    summary.update(total=2, corpora={'diagnostic': 2}, queue_sha256=sha(queue), launcher_template_sha256=sha(launcher), physical_work_root=str(ROOT), original_path_link=str(Path('G:/deltasieve-work/post-icde2027') / NEW), scope='Two current-source candidate-only chart counterfactuals, prepared only. Run at an independently verified vacant lane; maximum two comparisons/four profiles. Raw findings remain review-required; no corpus coverage.')
    output.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    ROOT.mkdir()
    print(json.dumps(dict(package=NEW, status='two_current_source_candidate_only_controls_prepared_not_run', source_sha256=sha(original), summary_sha256=sha(output))))


if __name__ == '__main__':
    main()
