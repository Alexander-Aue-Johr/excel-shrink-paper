"""Prepare private native controls on the built candidate, retaining all saved states."""
import gzip
import json
from pathlib import Path
from producer_revision_evidence import digest
from native_attempt_inputs import validate_assignment

BASE = Path(__file__).parent
TEMPLATE = 'production-v107-worker1-batch0001-next6-20261204'
NEW = 'qualification-v108-worker1-batch0002-next3-20261204'
ROOT = Path('I:/deltasieve-work/post-icde2027') / NEW
BUILD = BASE / 'combined-column-build-proof-2095-20261204.json'
FIXTURES = BASE / 'column-native-fixtures-2099-20261204.json'


def main():
    build = json.loads(BUILD.read_bytes())
    assert build['status'] == 'isolated_combined_column_runtime_built_pending_native_qualification'
    assert build['build']['returncode'] == 0 and build['build']['job_counters']['active_processes'] == 0
    for name, identity in build['files'].items():
        assert digest(Path(build['runtime']) / name) == identity
    tests = json.loads(Path(build['tests']).read_bytes())
    assert digest(build['tests']) == build['tests_sha256']
    assert all(r['returncode'] == 0 and r['job_counters']['active_processes'] == 0 for r in tests['results'])
    fixtures = json.loads(FIXTURES.read_bytes())
    assignments = []
    for fixture in fixtures['fixtures']:
        a, z = fixture['files']
        assignments.append(dict(corpus='diagnostic', name=fixture['kind'] + '.xlsx',
            original=a['path'], original_sha256=a['sha256'],
            sheetshrink=z['path'], sheetshrink_sha256=z['sha256'],
            diagnostic_provenance=dict(control_type='column_override_' + fixture['kind'],
                fixture_manifest=str(FIXTURES), fixture_manifest_sha256=digest(FIXTURES),
                expected=fixture['expected'], scope='Private native method qualification only; no corpus credit or researcher review.')))
    for index, row in enumerate(assignments, 881010):
        row['queue_index'] = index
        validate_assignment(row)
        for role in ('original', 'sheetshrink'):
            assert digest(row[role]) == row[role + '_sha256']
    summary_path = BASE / (TEMPLATE + '-summary.json')
    summary = json.loads(summary_path.read_bytes())
    template = BASE / ('run-' + TEMPLATE + '.py')
    assert digest(template) == summary['launcher_template_sha256']
    text = template.read_text().replace(TEMPLATE, NEW)
    text = text.replace('V:/deltasieve-work/post-icde2027/taskpane-fragment-runtime-v107-1936-20261204/runtime',
                        str(build['runtime']).replace(chr(92), '/'))
    text = text.replace('taskpane-fragment-build-proof-1936-20261204.json', BUILD.name)
    text = text.replace('isolated_taskpane_fragment_built_pending_native_qualification', build['status'])
    text = text.replace('isolated_fragment_ownership_scan_candidate_not_production_admitted', build['purpose'])
    text = text.replace("for result in candidate['tests'] + [candidate['build']]:", "for result in [candidate['build']]:")
    text = text.replace("('V', 8)", "('V', 32), ('I', 16)")
    lines = text.splitlines()
    root_lines = [i for i, line in enumerate(lines) if line.startswith('ROOT = Path(')]
    assert len(root_lines) == 1
    lines[root_lines[0]] = 'ROOT = Path(' + repr(str(ROOT)) + ')'
    text = '\n'.join(lines) + '\n'
    launcher = BASE / ('run-' + NEW + '.py')
    queue = BASE / (NEW + '-queue.jsonl.gz')
    output = BASE / (NEW + '-summary.json')
    assert not any(path.exists() for path in (ROOT, launcher, queue, output))
    compile(text, str(launcher), 'exec')
    with launcher.open('x', encoding='utf-8') as stream:
        stream.write(text)
    with gzip.open(queue, 'xt', encoding='utf-8') as stream:
        for row in assignments:
            stream.write(json.dumps(row) + '\n')
    summary.update(total=len(assignments), corpora={'diagnostic': len(assignments)},
        queue_sha256=digest(queue), launcher_template_sha256=digest(launcher),
        runtime_binary_sha256=build['binary_sha256'], runtime_manifest_sha256=digest(BUILD),
        physical_work_root=str(ROOT), original_path_link=str(Path('G:/deltasieve-work/post-icde2027') / NEW),
        fixture_manifest_sha256=digest(FIXTURES), tests_sha256=build['tests_sha256'],
        scope='Private v108/v71 controls plus exact BayClams repeat; retain saved states. Start only after one existing lane exits at a verified closed boundary. Maximum two comparisons / four pooled profiles. No production admission or automatic corpus credit.')
    with output.open('x', encoding='utf-8') as stream:
        json.dump(summary, stream, indent=2)
    ROOT.mkdir()
    print(json.dumps(dict(status='prepared_not_run', package=NEW, count=len(assignments))))


if __name__ == '__main__':
    main()
