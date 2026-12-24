"""Check actual captured scope and reject fabricated exclusions/extra captures."""
from copy import deepcopy
import json
from pathlib import Path
import time

from worksheet_group_capture_scope_evidence_v1 import verify_capture_scope
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent


def main():
    witnesses, rejections, bindings = [], [], {}
    for filename in ('grouped-view-pilot-native-20261213-2444.json',
                     'grouped-native-contrasts-20261213-2449.json',
                     'grouped-cross-sheet-native-20261213-2457.json',
                     'grouped-regression-native-20261213-2459.json'):
        path = BASE / filename
        bindings[str(path)] = digest(path)
        for result in json.loads(path.read_bytes())['results']:
            report_path = Path(result['report'])
            assert digest(report_path) == result['report_sha256']
            report = json.loads(report_path.read_bytes())
            actual = verify_capture_scope(report)
            witnesses.append(dict(id=result['id'], report=str(report_path),
                                  report_sha256=result['report_sha256'], evidence=actual))
            target = report['observation_view']['worksheets'][0]['name']
            for label in ('outside_capture', 'excluded_target', 'negative_count', 'unknown_lane'):
                changed = deepcopy(report)
                if label == 'outside_capture':
                    changed['comparisons'][0]['findings'].append(
                        dict(sheet='Unrequested worksheet', pixels_compared=True, pixels_differ=False))
                else:
                    exclusions = changed.setdefault('observation_scope_exclusions', {})
                    if label == 'excluded_target':
                        exclusions.setdefault('worksheet_candidate_visits', {})[target] = 1
                    elif label == 'negative_count':
                        exclusions.setdefault('worksheet_candidate_visits', {})['Unrequested worksheet'] = -1
                    else:
                        exclusions.setdefault('charts', {})['Unknown'] = {'Unrequested worksheet': 1}
                try:
                    verify_capture_scope(changed)
                except ValueError:
                    rejections.append(dict(id=result['id'], case=label))
                else:
                    raise AssertionError('Accepted malformed capture scope: ' + label)
    for name in (Path(__file__).name, 'worksheet_group_capture_scope_evidence_v1.py'):
        bindings[str(BASE / name)] = digest(BASE / name)
    proof = dict(at=time.time(), witnesses=witnesses, rejections=rejections, bindings=bindings,
                 corpus_credit=False, scope='Actual grouped capture selection; exclusions do not assert equality.')
    (BASE / 'grouped-capture-scope-controls-20261213-2462.json').write_text(
        json.dumps(proof, indent=2, ensure_ascii=True), encoding='utf-8')
    print(json.dumps({'actual_groups': len(witnesses), 'forgeries_rejected': len(rejections)}))


if __name__ == '__main__':
    main()
