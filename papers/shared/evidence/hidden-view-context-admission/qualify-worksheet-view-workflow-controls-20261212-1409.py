"""Exercise complete view/default workflows and independent negative outcomes."""
import copy
import json
from pathlib import Path
import time

import worksheet_view_full_workflow_evidence_v2 as verifier

BASE = Path(__file__).parent
STAGE = BASE / 'worksheet-view-runtime-candidate-20261212-1388.json'
AUDIT = BASE / 'worksheet-view-complete-private-audit-20261212-1404.json'
ALIASES = BASE / 'shared-local-combined-alias-audit-20261212-1322.json'


def mutations(qualification, has_view):
    fields = [
        ('boolean_version', ['version'], True),
        ('report_hash', ['raw_record', 'report_sha256'], '0' * 64),
        ('bundle_hash', ['raw_record', 'bundle_sha256'], '0' * 64),
        ('raw_source', ['raw_record', 'original_sha256'], '0' * 64),
        ('opening_source', ['opening_record', 'original_sha256'], '0' * 64),
        ('receipt_source', ['opening_workflow', 'original_sha256'], '0' * 64),
        ('binary', ['opening_workflow', 'binary_hashes', 'native'], '0' * 64),
        ('command', ['opening_workflow', 'native', 'command'], []),
        ('exit', ['opening_workflow', 'native', 'returncode'], 1),
        ('active_process', ['opening_workflow', 'native', 'job_counters', 'active_processes'], 1),
    ]
    if has_view:
        fields.extend([
            ('missing_view', ['observation_view_evidence'], None),
            ('wrong_view', ['observation_view_evidence', 'worksheet'], 'Another worksheet'),
        ])
    else:
        fields.append(('invented_view', ['observation_view_evidence'], {'worksheet': 'Hidden'}))
    for label, path, value in fields:
        changed = copy.deepcopy(qualification)
        section = changed
        for key in path[:-1]:
            section = section[key]
        section[path[-1]] = value
        yield label, changed
    if has_view:
        changed = copy.deepcopy(qualification)
        changed['opening_record'].pop('raw_input_identity')
        yield 'lost_raw_mapping', changed
        changed = copy.deepcopy(qualification)
        changed['raw_record'] = copy.deepcopy(changed['opening_record'])
        yield 'opening_record_as_corpus_record', changed


def verify(qualification):
    return verifier.verify_workflow(qualification, STAGE, AUDIT, ALIASES)


def main():
    prior = BASE / 'worksheet-view-full-workflow-proof-20261212-1407.json'
    proof = json.loads(prior.read_bytes())
    passed, rejected, false_returns = [], [], []
    for row in proof['records']:
        path = Path(row['qualification'])
        assert verifier.digest(path) == row['qualification_sha256']
        qualification = json.loads(path.read_bytes())
        assert verify(qualification)
        passed.append(row['id'])
        for label, changed in mutations(qualification, row['view']):
            try:
                verify(changed)
            except (ValueError, KeyError, TypeError):
                rejected.append({'case': row['id'], 'mutation': label})
            else:
                raise AssertionError('Altered workflow accepted: ' + label)
        for name in ['verify_pivot_selection_sources', 'verify_chart_plan_sources',
                     'verify_shared_string_plan_sources', 'verify_alias_preparation_sources']:
            original = getattr(verifier, name)
            try:
                setattr(verifier, name, lambda *args, **kwargs: False)
                try:
                    verify(qualification)
                except ValueError:
                    false_returns.append({'case': row['id'], 'source_audit': name})
                else:
                    raise AssertionError('Negative source-audit result ignored: ' + name)
            finally:
                setattr(verifier, name, original)
    assert len(passed) == 5 and len(rejected) == 64 and len(false_returns) == 20
    paths = [Path(__file__), prior, STAGE, AUDIT, ALIASES,
             BASE / 'worksheet_view_full_workflow_evidence_v2.py',
             BASE / 'worksheet_view_native_evidence_v2.py',
             BASE / 'worksheet_view_package_evidence_v1.py',
             BASE / 'shared_string_native_evidence_v3.py',
             BASE / 'worksheet-view-gate-branch-20261212-1407.json']
    result = {'at': time.time(), 'status': 'five_full_workflows_and_84_negative_controls_passed',
              'passed': passed, 'rejected': rejected, 'negative_source_returns_rejected': false_returns,
              'bindings': {str(path): verifier.digest(path) for path in paths},
              'scope': 'Qualification only. No corpus credit or production activation.'}
    with (BASE / 'worksheet-view-workflow-controls-20261212-1409.json').open('x') as stream:
        json.dump(result, stream, indent=2)
    print('Five full workflows passed;64forgeries and20negative source-audit returns rejected.')


if __name__ == '__main__':
    main()
