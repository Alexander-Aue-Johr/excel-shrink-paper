"""Bind current-candidate profile and cache fault checks to the frozen source."""
import importlib.util
import json
from pathlib import Path
import time

BASE = Path(__file__).parent
spec = importlib.util.spec_from_file_location('bounded_tests', BASE / 'run-uniform-background-diagnostic-tests-568-20261203.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.ROOT = Path('G:/deltasieve-work/post-icde2027/retention-parallel-tests-600-20261203')


def main():
    stage_path = BASE / 'retention-parallel-source-stage-599-20261203.json'
    stage_sha = runner.digest(stage_path)
    stage = json.loads(stage_path.read_bytes())
    source = Path(stage['source'])
    assert all(runner.digest(source / name) == identity for name, identity in stage['source_hashes'].items())
    runner.ROOT.mkdir()
    (runner.ROOT / 'temp').mkdir()
    results = []
    for label, selection in [('retention-evidence', 'validation_report::evidence::compression_tests')]:
        results.append(runner.run([str(Path.home() / '.cargo/bin/cargo.exe'), 'test', '--offline', '--locked',
            '--manifest-path', str(source / 'Cargo.toml'), '-p', 'excel-shrink-cli', '--lib',
            '--jobs', '2', selection, '--', '--nocapture'], label))
    assert runner.digest(stage_path) == stage_sha
    assert all(runner.digest(source / name) == identity for name, identity in stage['source_hashes'].items())
    proof = {'at':time.time(),'status':'retention_parallel_focused_tests_completed',
        'source_stage':str(stage_path),'source_stage_sha256':stage_sha,'results':results,
        'scope':'Focused retention tests: serial/batched bytes and aliases, protected differences, transparent pixels, large PNG fallback and failure without completion manifest. Actual large-case benchmark and native/browser qualification remain required.'}
    target = BASE / 'retention-parallel-test-proof-600-20261203.json'
    assert not target.exists()
    target.write_text(json.dumps(proof,indent=2))
    print(proof['status'])


if __name__ == '__main__':
    main()
