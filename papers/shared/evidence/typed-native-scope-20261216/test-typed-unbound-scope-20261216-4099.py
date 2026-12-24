"""Check real empty-ID declarations without granting an empty-sheet waiver."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import time
import zipfile

from producer_revision_evidence import digest
from typed_normal_capture_scope_v2 import verify_capture_scope, verify_typed_scope, verify_unbound_declarations

BASE = Path(__file__).parent
PROOF = BASE / 'typed-unbound-scope-controls-20261216-4099.json'


def must_reject(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError('Invalid scope was accepted')


def main():
    assert not PROOF.exists()
    plan_path = BASE / 'current-normal-remaining6-plan-20261216-4074.json'
    native_path = BASE / 'current-normal-remaining6-native-20261216-4075.json'
    plan, native = [json.loads(p.read_bytes()) for p in (plan_path, native_path)]
    controls = []
    bindings = {str(p): digest(p) for p in (Path(__file__), BASE / 'typed_normal_capture_scope_v2.py', plan_path, native_path)}
    for case, result in zip(plan['pilot'], native['results'], strict=True):
        report_path = Path(result['report'])
        assert digest(report_path) == result['report_sha256']
        report = json.loads(report_path.read_bytes())
        scope = verify_capture_scope(report, case['original'], case['candidate'])
        inventory = scope['typed_inventory']
        unbound = [s for s in inventory if s['kind'] == 'unresolved']
        assert unbound and all(s in scope['supplemental_contexts_not_admitted'] or any(p['name'] == s['name'] for p in scope['supplemental_contexts_not_admitted']) for s in unbound)
        controls.append(dict(id=case['id'], control='real_closed_native_scope_unbound_stays_pending', unbound=len(unbound), result='passed'))
        changed = deepcopy(inventory)
        changed[next(i for i, s in enumerate(changed) if s['kind'] == 'unresolved')]['relationship'] = {'target': 'unknown'}
        must_reject(lambda: verify_typed_scope(report, changed, changed, case['original_sha256']))
        controls.append(dict(id=case['id'], control='nonempty_unresolved_relationship_rejected', result='passed'))
        for path in (report_path, Path(case['original']), Path(case['candidate'])):
            bindings[str(path)] = digest(path)
    fixture_inventory = [dict(name='Module1', order=0, kind='unresolved', state='veryHidden', relationship={})]
    with tempfile.TemporaryDirectory(prefix='typed-unbound-') as directory:
        for id_attribute, expected in (('', True), (' r:id=""', True), (' r:id="rIdMissing"', False)):
            path = Path(directory) / 'fixture.xlsx'
            xml = '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Module1" state="veryHidden"' + id_attribute + '/></sheets></workbook>'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('xl/workbook.xml', xml)
            if expected:
                verify_unbound_declarations(path, fixture_inventory)
            else:
                must_reject(lambda: verify_unbound_declarations(path, fixture_inventory))
            controls.append(dict(control='raw_declaration_' + repr(id_attribute), result='passed', synthetic=True))
    assert len(controls) == 15
    PROOF.write_text(json.dumps(dict(at=time.time(), status='real_six_and_unbound_controls_passed', controls=controls, bindings=bindings,
                                    scope='Only normal typed inventory validation. All unbound declarations remain separate pending contexts; no empty-sheet or capture waiver.'), indent=2), encoding='utf-8')
    print('15 controls passed; unresolved scope remains pending.')


if __name__ == '__main__':
    main()
