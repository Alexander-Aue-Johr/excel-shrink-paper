"""Prepare two private controls and one exact peanut pair for the isolated candidate."""
import gzip
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from native_attempt_inputs import validate_assignment

BASE = Path(__file__).parent
OLD = 'production-v102-worker2-batch0001-next4-20261204'
NEW = 'production-v106-worker1-batch0001-next3-20261204'
ROOT = Path('V:/deltasieve-work/post-icde2027') / NEW
INPUTS = Path('V:/deltasieve-work/post-icde2027/color-scale-extent-native-inputs-1816-20261204')
FIXTURES = Path('V:/deltasieve-work/post-icde2027/color-scale-tail-fixtures-1774-20261204')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    manifest_path = BASE / 'color-scale-extent-build-proof-1804-20261204.json'
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest['status'] == 'isolated_color_scale_extent_built_pending_native_qualification'
    for name, identity in manifest['files'].items():
        assert sha(Path(manifest['runtime']) / name) == identity
    for result in manifest['tests'] + [manifest['build']]:
        assert result['returncode'] == 0 and result['job_counters']['active_processes'] == 0
    assert not INPUTS.exists()
    INPUTS.mkdir()
    equal_source = FIXTURES / 'empty-tail-original.xlsx'
    equal_copy = INPUTS / 'empty-tail-payload-identical.xlsx'
    shutil.copyfile(equal_source, equal_copy)
    with zipfile.ZipFile(equal_copy, 'a') as archive:
        archive.comment = b'Independent private color-scale display control'
    with zipfile.ZipFile(equal_source) as left, zipfile.ZipFile(equal_copy) as right:
        assert left.namelist() == right.namelist()
        assert all(left.read(name) == right.read(name) for name in left.namelist())
    actual_path = Path('V:/deltasieve-work/post-icde2027/production-v97-worker1-batch0011-resume-20261204/case-037582/receipt.json')
    actual = json.loads(actual_path.read_bytes())
    pairs = [
        ('equal-formula-scale.xlsx', equal_source, equal_copy, 'no_differences'),
        ('changed-extremum.xlsx', FIXTURES / 'changed-extremum-original.xlsx',
         FIXTURES / 'changed-extremum-candidate.xlsx', 'visible_difference'),
        (actual['name'], Path(actual['original']), Path(actual['sheetshrink']), 'actual_pair_repeat'),
    ]
    rows = []
    for index, (name, original, candidate, expected) in enumerate(pairs, 862000):
        for path in (original, candidate):
            with zipfile.ZipFile(path) as archive:
                assert not any(part.startswith(('xl/externalLinks/', 'xl/queryTables/'))
                               or part == 'xl/connections.xml' for part in archive.namelist())
        row = dict(queue_index=index, corpus='diagnostic', name=name,
                   original=str(original), original_sha256=sha(original),
                   sheetshrink=str(candidate), sheetshrink_sha256=sha(candidate),
                   diagnostic_provenance=dict(control_type='isolated_color_scale_display_extent',
                       expected=expected, actual_receipt=str(actual_path),
                       actual_receipt_sha256=sha(actual_path),
                       scope='Three frozen inputs only. No external-data parts. '
                             'No production-method admission or automatic corpus credit.'))
        validate_assignment(row)
        rows.append(row)
    assert rows[-1]['original_sha256'] == actual['original_sha256']
    assert rows[-1]['sheetshrink_sha256'] == actual['sheetshrink_sha256']
    summary = json.loads((BASE / (OLD + '-summary.json')).read_bytes())
    template = BASE / ('run-' + OLD + '.py')
    assert sha(template) == summary['launcher_template_sha256']
    text = template.read_text(encoding='utf-8').replace(OLD, NEW)
    old_runtime = 'V:/deltasieve-work/post-icde2027/taskpane-combined-runtime-v102-1538-20261204/runtime'
    assert text.count(old_runtime) == 3
    text = text.replace(old_runtime, str(manifest['runtime']).replace(chr(92), '/'))
    text = text.replace('taskpane-combined-build-proof-1538-20261204.json', manifest_path.name)
    text = text.replace('isolated_combined_taskpane_runtime_built_pending_native_qualification',
                        'isolated_color_scale_extent_built_pending_native_qualification')
    text = text.replace('isolated_foreign_taskpane_preservation_candidate_not_production_admitted',
                        'isolated_color_scale_extent_candidate_not_production_admitted')
    launcher = BASE / ('run-' + NEW + '.py')
    queue = BASE / (NEW + '-queue.jsonl.gz')
    output = BASE / (NEW + '-summary.json')
    assert not any(path.exists() for path in (ROOT, launcher, queue, output))
    compile(text, str(launcher), 'exec')
    launcher.write_text(text, encoding='utf-8')
    with gzip.open(queue, 'xt', encoding='utf-8') as stream:
        for row in rows:
            stream.write(json.dumps(row) + '\n')
    summary.update(total=3, corpora={'diagnostic': 3}, queue_sha256=sha(queue),
                   launcher_template_sha256=sha(launcher), runtime_manifest_sha256=sha(manifest_path),
                   runtime_binary_sha256=manifest['binary_sha256'], physical_work_root=str(ROOT),
                   original_path_link=str(Path('G:/deltasieve-work/post-icde2027') / NEW),
                   derived_from_launcher=dict(path=str(template), sha256=sha(template)),
                   scope='Isolated policy70 display-footprint experiment. Known fixed input set only; '
                         'no third comparison/fifth profile, production release or automatic coverage. '
                         'Retain native saved states and all failures. Broader schema/external-data '
                         'guards require further qualification before production admission.')
    output.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    ROOT.mkdir()
    print(json.dumps({'status': 'three_isolated_native_comparisons_prepared_not_run', 'package': NEW}))


if __name__ == '__main__':
    main()
