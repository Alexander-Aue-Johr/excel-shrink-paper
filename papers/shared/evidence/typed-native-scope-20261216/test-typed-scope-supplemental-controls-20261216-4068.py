"""Check ordinary/hidden compatibility and that special tabs gain no inferred credit."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import time

from typed_normal_capture_scope_v1 import verify_typed_scope
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
OUTPUT = BASE / 'typed-scope-supplemental-controls-20261216-4068.json'


def load_case(root, inventory):
    binding = json.loads((root / 'start-binding.json').read_bytes())['case']
    report_path = root / 'retained/report.json'
    report = json.loads(report_path.read_bytes())
    for role in ('original', 'candidate'):
        assert digest(binding[role]) == binding[role + '_sha256']
    left, right = [inventory(Path(binding[role])) for role in ('original', 'candidate')]
    return report, left, right, binding['original_sha256'], report_path


def main():
    assert not OUTPUT.exists()
    source = BASE / 'inventory-prior157-pending-sources-20261216-3800.py'
    spec = importlib.util.spec_from_file_location('supplemental_controls_inventory', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    native_root = Path('G:/deltasieve-work/post-icde2027')
    roots = [native_root / 'ns3961-c5776a028551eac1e7e22b7404899eff65a082c34875932d6983c8a24b60e3bf',
             native_root / 'ns3961-489d5a09331c02619554125e6dd779c264d18464e6990d8b9b2c5df393cf9d22']
    controls, paths = [], [Path(__file__), source, BASE / 'typed_normal_capture_scope_v1.py']
    for root in roots:
        report, left, right, sha, report_path = load_case(root, module.inventory)
        result = verify_typed_scope(report, left, right, sha)
        hidden = [sheet for sheet in left if sheet['state'] != 'visible']
        assert all(any(row['name'] == sheet['name'] for row in result['supplemental_contexts_not_admitted']) for sheet in hidden)
        controls.append(dict(label=root.name, passed=True, raw_declared_tabs=len(left), hidden_contexts_not_admitted=len(hidden)))
        paths.extend((report_path, root / 'start-binding.json'))
    root = native_root / 'ns3961-40081e0a520bcb223c6f2fd589845b3187700bcf85ea9f84cb6feabab7fb08a6'
    report, original, candidate, sha, report_path = load_case(root, module.inventory)
    r, a, b = deepcopy(report), deepcopy(original), deepcopy(candidate)
    name = a[1]['name']
    for sheets in (a, b):
        sheets[1].update(kind='unresolved', state='veryHidden', relationship=None)
    r['workbook_inventory']['sheets'][1]['state'] = 'veryHidden'
    for lane in ('O', 'SD'):
        r['native_worksheet_inventories'][lane]['inventory']['items'][0]['visibility'] = 'VeryHidden'
    result = verify_typed_scope(r, a, b, sha)
    assert name not in result['normal_visible_targets']
    assert any(row['name'] == name and row['kind'] == 'unresolved' for row in result['supplemental_contexts_not_admitted'])
    controls.append(dict(label='unbound native presence without empty properties stays supplemental', passed=True))
    for sheets in (a, b):
        sheets[1]['relationship'] = {'Type': 'unknown'}
    try:
        verify_typed_scope(r, a, b, sha)
    except ValueError:
        controls.append(dict(label='unknown relationship cannot masquerade as an unbound declaration', passed=True))
    else:
        raise AssertionError('Unknown relationship incorrectly accepted')
    r, a, b = deepcopy(report), deepcopy(original), deepcopy(candidate)
    for sheets in (a, b):
        sheets[1].update(kind='dialogsheet', relationship={'Type': 'dialogsheet', 'Target': 'dialogsheets/sheet1.xml'})
    for lane in ('O', 'SD'):
        native = r['native_worksheet_inventories'][lane]['inventory']
        native['items'].pop(0)
        native['count'] -= 1
    for pair in r['comparisons']:
        pair['findings'] = [item for item in pair['findings'] if item['sheet'] != name]
        pair['charts'] = [item for item in pair['charts'] if item['sheet'] != name]
    result = verify_typed_scope(r, a, b, sha)
    assert name not in result['normal_visible_targets']
    assert any(row['name'] == name and row['kind'] == 'dialogsheet' for row in result['supplemental_contexts_not_admitted'])
    controls.append(dict(label='dialog sheet absent from Office.js stays explicit supplemental scope', passed=True))
    paths.extend((report_path, root / 'start-binding.json'))
    proof = dict(at=time.time(), status='ordinary_hidden_and_special_pending_scope_controls_passed', controls=controls,
        bindings={str(path): digest(path) for path in paths}, scope='Two real closed ordinary/hidden cases and three synthetic source-inventory controls. Tests only the typed projection contract. Synthetic declarations are not corpus evidence. No empty, hidden/dialog, primary admission or researcher verdict inferred.')
    OUTPUT.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(dict(status=proof['status'], controls=len(controls))))


if __name__ == '__main__':
    main()
