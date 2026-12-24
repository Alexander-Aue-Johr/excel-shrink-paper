"""Exercise typed inventory checks with a real chart-sheet observation and mutations."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import time

from typed_normal_capture_scope_v1 import verify_typed_scope
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
CASE = Path('G:/deltasieve-work/post-icde2027/ns3961-40081e0a520bcb223c6f2fd589845b3187700bcf85ea9f84cb6feabab7fb08a6')
OUTPUT = BASE / 'typed-normal-scope-controls-20261216-4067.json'


def main():
    assert not OUTPUT.exists()
    source = BASE / 'inventory-prior157-pending-sources-20261216-3800.py'
    spec = importlib.util.spec_from_file_location('controls_inventory', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report_path = CASE / 'retained/report.json'
    report = json.loads(report_path.read_bytes())
    binding = json.loads((CASE / 'start-binding.json').read_bytes())['case']
    inventories = [module.inventory(Path(binding[role])) for role in ('original', 'candidate')]
    assert all(digest(binding[role]) == binding[role + '_sha256'] for role in ('original', 'candidate'))
    result = verify_typed_scope(report, *inventories, binding['original_sha256'])
    assert len(result['typed_inventory']) == 7 and len(result['normal_visible_targets']) == 6
    assert [row['name'] for row in result['native_visible_chartsheet_exports']] == ['Chart3']
    controls = []

    def rejected(label, mutate):
        candidate = deepcopy(report)
        left, right = deepcopy(inventories)
        mutate(candidate, left, right)
        try:
            verify_typed_scope(candidate, left, right, binding['original_sha256'])
        except ValueError as error:
            controls.append(dict(label=label, rejected=True, reason=str(error)))
        else:
            raise AssertionError('Unexpected acceptance: ' + label)

    rejected('native worksheet missing', lambda r, a, b: r['native_worksheet_inventories']['O']['inventory']['items'].pop())
    rejected('wrong native position after chart-sheet gap', lambda r, a, b: r['native_worksheet_inventories']['O']['inventory']['items'][0].update(position=0))
    rejected('wrong native visibility', lambda r, a, b: r['native_worksheet_inventories']['SD']['inventory']['items'][0].update(visibility='Hidden'))
    rejected('native collection changed', lambda r, a, b: r['native_worksheet_inventories']['O']['inventory'].update(collection='Excel.Workbook.sheets'))
    rejected('native count is boolean', lambda r, a, b: r['native_worksheet_inventories']['O']['inventory'].update(count=True))
    rejected('incomplete native inventory', lambda r, a, b: r['native_worksheet_inventories']['SD']['inventory'].update(complete=False))
    rejected('candidate type differs', lambda r, a, b: b[0].update(kind='worksheet'))
    rejected('visible chart-sheet observation missing', lambda r, a, b: r['comparisons'][0]['charts'].pop())
    rejected('visible chart has no pixels', lambda r, a, b: r['comparisons'][0]['charts'][-1].update(pixels_compared=False))
    rejected('visible chart export unavailable', lambda r, a, b: r['comparisons'][0]['charts'][-1].update(right_rendering='unavailable'))
    rejected('wrong export method', lambda r, a, b: r['comparisons'][0]['charts'][-1]['left_geometry'].update(export_method='unknown'))
    rejected('wrong chart visibility', lambda r, a, b: r['comparisons'][0]['charts'][-1]['left_geometry'].update(visibility=0))
    rejected('invalid chart dimensions', lambda r, a, b: r['comparisons'][0]['charts'][-1]['left_geometry'].update(width=0))
    rejected('unknown raw source family', lambda r, a, b: (a[0].update(kind='unknown'), b[0].update(kind='unknown')))
    rejected('unresolved visible binding not hidden worksheet', lambda r, a, b: (a[0].update(kind='unresolved', relationship=None), b[0].update(kind='unresolved', relationship=None)))
    rejected('explicit view cannot substitute for normal view', lambda r, a, b: r.update(observation_view={'version': 2}))
    rejected('unknown declared capture target', lambda r, a, b: r['comparisons'][0]['charts'][0].update(sheet='Missing'))
    rejected('excluded worksheet visits', lambda r, a, b: r.update(observation_scope_exclusions={'worksheet_candidate_visits': {'O': 1}}))
    proof = dict(at=time.time(), status='real_typed_chart_sheet_positive_and18_negative_controls_passed',
        positive=dict(declared_tabs=7, officejs_worksheets=6, native_visible_chartsheet_exports=1),
        controls=controls, bindings={str(path): digest(path) for path in (Path(__file__), source, BASE / 'typed_normal_capture_scope_v1.py', report_path, CASE / 'start-binding.json')},
        scope='Tests the scope verifier, not Excel rendering or new source admission. Real chart tab remains distinct from six Office.js worksheets. Mutants reject missing/wrong identities, family, visibility, positions, exports, dimensions, exclusions and observation-view substitution. No hidden or empty-context credit.')
    assert len(controls) == 18
    OUTPUT.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(dict(status=proof['status'], negative_controls=len(controls))))


if __name__ == '__main__':
    main()
