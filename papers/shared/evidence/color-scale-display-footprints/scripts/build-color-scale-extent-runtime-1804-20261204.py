"""Freeze and test a color-scale display candidate; never replace live binaries."""
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

BASE = Path(__file__).parent
OLD = BASE / 'color-scale-extent-source-stage-1794-20261204.json'
CHECKOUT = Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
ROOT = Path('V:/deltasieve-work/post-icde2027/color-scale-extent-runtime-v106-1804-20261204')
CHANGED = [
    'excel-shrink-cli/src/regression/targeted_comparison/xml_changes.rs',
    'excel-shrink-cli/src/regression/targeted_comparison/cell_stream.rs',
    'excel-shrink-cli/src/regression/targeted_comparison/conditional_formatting/mod.rs',
    'excel-shrink-cli/src/regression/targeted_comparison/conditional_formatting/color_scale_extent.rs',
    'excel-shrink-cli/src/regression/targeted_comparison/conditional_formatting/tests.rs',
    'excel-shrink-cli/src/regression/targeted_comparison.rs',
    'excel-shrink-cli/src/regression/targeted_comparison/reporting.rs',
    'excel-shrink-cli/src/validation/capture.rs',
]


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    old = json.loads(OLD.read_bytes())
    assert not ROOT.exists()
    ROOT.mkdir()
    (ROOT / 'temp').mkdir()
    source = ROOT / 'source'
    hashes = dict(old['source_hashes'])
    for name, identity in hashes.items():
        previous = Path(old['source']) / name
        assert sha(previous) == identity
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(previous, target)
    for name in CHANGED:
        shutil.copyfile(CHECKOUT / name, source / name)
        hashes[name] = sha(source / name)
    stage_path = BASE / 'color-scale-extent-source-stage-1804-20261204.json'
    stage = dict(source=str(source), source_hashes=hashes, baseline=str(OLD),
                 baseline_sha256=sha(OLD), changed=CHANGED,
                 scope='Isolated runtime102 plus policy70 color-scale display bounds. '
                       'Tests/native counterexamples/actual-repeat admission are still required.')
    assert not stage_path.exists()
    stage_path.write_text(json.dumps(stage, indent=2), encoding='utf-8')
    spec = importlib.util.spec_from_file_location('owned_build', BASE / 'run-uniform-background-diagnostic-tests-568-20261203.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    runner.ROOT = ROOT
    original_require = runner.native.require_resources

    def require_resources():
        original_require()
        assert shutil.disk_usage('V:/').free >= 32 * 2**30, 'V reserve reached'

    runner.native.require_resources = require_resources
    cargo = str(Path.home() / '.cargo/bin/cargo.exe')
    common = ['--offline', '--locked', '--manifest-path', str(source / 'Cargo.toml'), '--jobs', '2']
    tests = []
    for selection in ['regression::targeted_comparison::conditional_formatting',
                      'regression::targeted_comparison::cell_stream',
                      'regression::targeted_comparison::xml_changes']:
        tests.append(runner.run([cargo, 'test', *common, '-p', 'excel-shrink-cli', '--lib',
                                 selection, '--', '--quiet'], selection.replace('::', '-')))
    build = runner.run([cargo, 'build', *common, '--release', '-p', 'excel-shrink-cli',
                        '--bin', 'deltasieve', '--message-format=json-render-diagnostics'], 'candidate-build')
    artifacts = []
    for line in (ROOT / 'candidate-build.log').read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get('reason') == 'compiler-artifact' and record.get('target', {}).get('name') == 'deltasieve' and record.get('executable'):
            artifacts.append(Path(record['executable']))
    assert len(artifacts) == 1
    assert all(sha(source / name) == identity for name, identity in hashes.items())
    baseline = json.loads((BASE / 'taskpane-combined-build-proof-1538-20261204.json').read_bytes())
    runtime = ROOT / 'runtime'
    runtime.mkdir()
    assets = {}
    for name, identity in baseline['files'].items():
        if name == 'deltasieve.exe':
            continue
        previous = Path(baseline['runtime']) / name
        assert sha(previous) == identity
        target = runtime / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(previous, target)
        assets[name] = sha(target)
    shutil.copyfile(artifacts[0], runtime / 'deltasieve.exe')
    assets['deltasieve.exe'] = sha(runtime / 'deltasieve.exe')
    proof = dict(status='isolated_color_scale_extent_built_pending_native_qualification',
                 stage=str(stage_path), stage_sha256=sha(stage_path), tests=tests, build=build,
                 binary=str(runtime / 'deltasieve.exe'), binary_sha256=assets['deltasieve.exe'],
                 runtime=str(runtime), files=assets,
                 purpose='isolated_color_scale_extent_candidate_not_production_admitted')
    (BASE / 'color-scale-extent-build-proof-1804-20261204.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({'status': proof['status'], 'binary_sha256': proof['binary_sha256']}))


if __name__ == '__main__':
    main()
