"""Exercise the two real implicit-coordinate inputs with an isolated producer."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec = importlib.util.spec_from_file_location('bounded', BASE / 'run-pfas-resave-before-shrink-20261201.py')
bounded = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bounded)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', required=True)
    args = parser.parse_args()
    version = args.version
    manifest_path = BASE / ('runtime-implicit-cell-font-scan-producer-v' + version + '-20261201.json')
    manifest = json.loads(manifest_path.read_text())
    binary = Path(manifest['runtime']) / 'sheetshrink.exe'
    assert digest(binary) == manifest['binary_sha256']
    root = Path('G:/deltasieve-work/post-icde2027/implicit-cell-font-scan-v' + version + '-real-controls-20261201')
    assert not root.exists()
    root.mkdir()
    inputs = root / 'inputs'
    inputs.mkdir()
    (root / 'temp').mkdir()
    rows = []
    with gzip.open(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt') as stream:
        for row in map(json.loads, stream):
            if row['name'] == 'cstove-spectra_53efde5d31e4.xlsx' or row['name'].endswith('de117b18eb1a.xlsx'):
                rows.append(row)
    assert len(rows) == 2
    for row in rows:
        assert digest(row['original']) == row['original_sha256']
        shutil.copyfile(row['original'], inputs / row['name'])
        assert digest(inputs / row['name']) == row['original_sha256']
    report = root / 'batch-report.json'
    command = [str(binary), 'shrink', str(inputs), str(root / 'optimized'),
               '--rayon-threads', '16', '--writer-workers', '2', '--max-active-workbooks', '1',
               '--parallel-range-chunk-size', '16777216', '--largest-first', '--batch-report', str(report)]
    started = time.time()
    environment = dict(os.environ, TEMP=str(root / 'temp'), TMP=str(root / 'temp'),
                       EXCEL_SHRINK_LOG_DIR=str(root / 'runtime-logs'))
    with (root / 'producer.log').open('wb') as log:
        with bounded.native.MemoryJob(bounded.native.HELPERS, 12 * 1024**3) as job:
            process = job.spawn(command, cwd='D:/DSV2', env=environment, stdout=log, stderr=log)
            bounded.psutil.Process(process.pid).nice(bounded.psutil.BELOW_NORMAL_PRIORITY_CLASS)
            while process.poll() is None:
                bounded.native.require_resources()
                if job.memory_events() or time.time() - started > 600:
                    job.terminate()
                    raise RuntimeError('Isolated control resource/time limit')
                time.sleep(2)
            counters = bounded.native.wait_for_owned_job_exit(job)
    receipt = dict(started=started, finished=time.time(), command=command, returncode=process.returncode,
                   binary_sha256=digest(binary), manifest_sha256=digest(manifest_path), job_counters=counters,
                   report_sha256=digest(report), summary=json.loads(report.read_text())['summary'], inputs=[])
    for row in rows:
        output = root / 'optimized' / row['name']
        receipt['inputs'].append(dict(name=row['name'], original_sha256=row['original_sha256'],
                                     output=str(output), output_sha256=digest(output) if output.is_file() else None,
                                     output_identical_to_original=output.is_file() and digest(output) == row['original_sha256']))
    (root / 'receipt.json').write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2), flush=True)
    raise SystemExit(process.returncode)


if __name__ == '__main__':
    main()
