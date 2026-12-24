"""Exercise actual grouped startup bindings and unchanged older view paths."""
from copy import deepcopy
import json
from pathlib import Path
import time

import startup_worksheet_source_evidence_v2 as prior
from startup_worksheet_group_source_evidence_v1 import verify_startup_sources
from worksheet_group_native_evidence_v1 import opening_input_record

BASE = Path(__file__).parent


def main():
    witnesses, rejections, bindings = [], [], {}
    for filename in ('grouped-cross-sheet-native-20261213-2457.json',
                     'grouped-regression-native-20261213-2459.json'):
        path = BASE / filename
        native_results = json.loads(path.read_bytes())
        bindings[str(path)] = prior.previous.digest(path)
        for result in native_results['results']:
            report_path = Path(result['report'])
            assert prior.previous.digest(report_path) == result['report_sha256']
            root = report_path.parent.parent
            case = json.loads((root / 'start-binding.json').read_bytes())['case']
            report = json.loads(report_path.read_bytes())
            receipt = json.loads((root / 'native-control.receipt.json').read_bytes())
            raw = dict(case, report=str(report_path))
            opening, view = opening_input_record(raw, receipt, report)
            actual = verify_startup_sources(root, report, opening, receipt['command'])
            assert len(actual) == 2
            witnesses.append(dict(id=result['id'], witnesses=actual, view=view))
            for label in ('raw_identity', 'view_identity', 'view_policy', 'missing_request'):
                changed, changed_report, command = deepcopy(opening), deepcopy(report), list(receipt['command'])
                if label == 'raw_identity':
                    changed['raw_input_identity']['original_sha256'] = '0' * 64
                elif label == 'view_identity':
                    changed['original_sha256'] = '0' * 64
                elif label == 'view_policy':
                    changed_report['observation_view']['policy'] = 'unqualified'
                else:
                    index = command.index('-WorksheetView')
                    del command[index:index + 2]
                try:
                    verify_startup_sources(root, changed_report, changed, command)
                except (ValueError, AssertionError):
                    rejections.append(dict(id=result['id'], case=label))
                else:
                    raise AssertionError('Accepted forged startup context: ' + label)
    legacy_paths = [
        Path('I:/deltasieve-work/post-icde2027/chartsheet-checkable-full-source-qualification-20261213-2390/ae9146a5/qualification.json')]
    single_proof = json.loads(Path('I:/deltasieve-work/post-icde2027/new-hidden-view-full-source-qualification-20261213-2420/proof.json').read_bytes())
    legacy_paths.append(Path(single_proof['records'][0]['qualification']))
    for path in legacy_paths:
        qualification = json.loads(path.read_bytes())
        report_path = Path(qualification['raw_record']['report'])
        report = json.loads(report_path.read_bytes())
        command = qualification['opening_workflow']['native']['command']
        opening = qualification['opening_record']
        root = report_path.parent.parent
        assert verify_startup_sources(root, report, opening, command) == prior.verify_startup_sources(
            root, report, opening, command)
        bindings[str(path)] = prior.previous.digest(path)
    for name in ('startup_worksheet_group_source_evidence_v1.py',
                 'worksheet_group_native_evidence_v1.py', 'worksheet_group_package_evidence_v1.py',
                 Path(__file__).name):
        bindings[str(BASE / name)] = prior.previous.digest(BASE / name)
    proof = dict(at=time.time(), witnesses=witnesses, rejections=rejections, bindings=bindings,
                 unchanged_legacy_paths=2, corpus_credit=False,
                 scope='Grouped source/startup binding controls, not full source gate admission.')
    (BASE / 'grouped-startup-controls-20261213-2466.json').write_text(
        json.dumps(proof, indent=2, ensure_ascii=True), encoding='utf-8')
    print(json.dumps({'actual_groups': len(witnesses), 'forgeries_rejected': len(rejections),
                      'unchanged_legacy_paths': 2}))


if __name__ == '__main__':
    main()
