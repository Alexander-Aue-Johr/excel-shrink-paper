"""Check view-aware startup identity binding and retain the untouched v1 path."""

from copy import deepcopy
import json
from pathlib import Path
import time

import startup_worksheet_source_evidence_v1 as previous
from startup_worksheet_source_evidence_v2 import verify_startup_sources

BASE = Path(__file__).parent


def load_qualification(path):
    qualification = json.loads(path.read_bytes())
    report_path = Path(qualification['raw_record']['report'])
    report = json.loads(report_path.read_bytes())
    return qualification, report_path.parent.parent, report


def main():
    source_proof = Path('I:/deltasieve-work/post-icde2027/new-hidden-view-full-source-qualification-20261213-2420/proof.json')
    proof = json.loads(source_proof.read_bytes())
    assert len(proof['records']) == 2 and not proof['unqualified']
    bindings = {str(source_proof): previous.digest(source_proof)}
    witnesses = []
    rejections = []
    for row in proof['records']:
        path = Path(row['qualification'])
        assert previous.digest(path) == row['qualification_sha256']
        qualification, root, report = load_qualification(path)
        command = qualification['opening_workflow']['native']['command']
        record = qualification['opening_record']
        actual = verify_startup_sources(root, report, record, command)
        assert len(actual) == 2
        assert all(witness['view_request_sha256'] == report['observation_view']['request_sha256']
                   for witness in actual)
        witnesses.append(dict(id=row['id'], witnesses=actual))
        bindings[str(path)] = previous.digest(path)
        for label in ['raw_identity', 'view_identity', 'view_policy', 'displayed_visibility', 'missing_request']:
            changed_record = deepcopy(record)
            changed_report = deepcopy(report)
            changed_command = list(command)
            if label == 'raw_identity':
                changed_record['raw_input_identity']['original_sha256'] = '0' * 64
            elif label == 'view_identity':
                changed_record['original_sha256'] = '0' * 64
            elif label == 'view_policy':
                changed_report['observation_view']['policy'] = 'unqualified-view'
            elif label == 'displayed_visibility':
                changed_report['observation_view']['displayed_visibility'] = 'hidden'
            else:
                index = changed_command.index('-WorksheetView')
                del changed_command[index:index + 2]
            try:
                verify_startup_sources(root, changed_report, changed_record, changed_command)
            except (ValueError, AssertionError) as error:
                rejections.append(dict(id=row['id'], case=label, error=type(error).__name__))
            else:
                raise AssertionError('Forged startup input accepted: ' + label)

    legacy = Path('I:/deltasieve-work/post-icde2027/chartsheet-checkable-full-source-qualification-20261213-2390/ae9146a5/qualification.json')
    qualification, root, report = load_qualification(legacy)
    assert report.get('observation_view') is None
    command = qualification['opening_workflow']['native']['command']
    record = qualification['opening_record']
    assert verify_startup_sources(root, report, record, command) == previous.verify_startup_sources(root, report, record, command)
    bindings[str(legacy)] = previous.digest(legacy)
    for path in [Path(__file__), BASE / 'startup_worksheet_source_evidence_v1.py',
                 BASE / 'startup_worksheet_source_evidence_v2.py', BASE / 'worksheet_view_native_evidence_v2.py']:
        bindings[str(path)] = previous.digest(path)
    result = dict(at=time.time(), witnesses=witnesses, rejections=rejections,
                  no_view_path_unchanged=True, bindings=bindings, coverage_credit=False,
                  scope='Two actual explicit-view startup bindings, ten rejected input/context forgeries and unchanged no-view path. No new native run, runtime admission or researcher review.')
    output = BASE / 'explicit-view-startup-qualified-controls-20261213-2421.json'
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    print('Two explicit views, ten rejected forgeries, unchanged no-view path.')


if __name__ == '__main__':
    main()
