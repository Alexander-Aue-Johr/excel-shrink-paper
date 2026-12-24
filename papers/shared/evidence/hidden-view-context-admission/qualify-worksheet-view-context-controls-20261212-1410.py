"""Reject forged report contexts before they can supply a visible-sheet census."""
import copy
import json
from pathlib import Path
import time

from shared_string_native_evidence_v3 import visible_worksheet_census
from worksheet_view_native_evidence_v2 import opening_input_record
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent


def mutations(report):
    fields = [
        (['observation_view', 'version'], True),
        (['observation_view', 'policy'], 'unknown'),
        (['observation_view', 'request_sha256'], '0' * 64),
        (['observation_view', 'worksheet'], 'Absent worksheet'),
        (['observation_view', 'worksheet_index'], True),
        (['observation_view', 'worksheet_index'], report['observation_view']['worksheet_index'] + 1),
        (['observation_view', 'displayed_visibility'], 'hidden'),
        (['observation_view', 'scope'], ''),
        (['observation_view', 'stored_visibility'], 'visible'),
        (['workbook_inventory', 'original_sha256'], '0' * 64),
    ]
    for role in ['original', 'default']:
        for field in ['source_sha256', 'prepared_sha256', 'workbook_xml_before_sha256',
                      'workbook_xml_after_sha256']:
            fields.append((['observation_view', role, field], '0' * 64))
        fields.extend([
            (['observation_view', role, 'worksheet_relationship_id'], 'another-id'),
            (['observation_view', role, 'worksheet_part'], 'xl/worksheets/not-the-target.xml'),
            (['observation_view', role, 'preserved_member_payloads'], True),
            (['observation_view', role, 'changed_parts'], []),
        ])
    for path, value in fields:
        changed = copy.deepcopy(report)
        section = changed
        for key in path[:-1]:
            section = section[key]
        section[path[-1]] = value
        yield '.'.join(path), changed
    changed = copy.deepcopy(report)
    changed['observation_view']['unknown_field'] = 1
    yield 'unknown_view_field', changed
    for lane in ['O', 'SD']:
        changed = copy.deepcopy(report)
        changed['native_worksheet_inventories'][lane]['inventory']['complete'] = False
        yield lane + '.incomplete_inventory', changed
        changed = copy.deepcopy(report)
        items = changed['native_worksheet_inventories'][lane]['inventory']['items']
        target = next(item for item in items if item['name'] == report['observation_view']['worksheet'])
        target['visibility'] = 'Hidden'
        yield lane + '.hidden_native_target', changed
        changed = copy.deepcopy(report)
        items = changed['native_worksheet_inventories'][lane]['inventory']['items']
        target = next(item for item in items if item['name'] == report['observation_view']['worksheet'])
        target['position'] += 1
        yield lane + '.wrong_native_order', changed


def main():
    proof = json.loads((BASE / 'worksheet-view-full-workflow-proof-20261212-1407.json').read_bytes())
    accepted, rejected = [], []
    for row in proof['records']:
        if not row['view']:
            continue
        qualification = json.loads(Path(row['qualification']).read_bytes())
        raw = qualification['raw_record']
        report = json.loads(Path(raw['report']).read_bytes())
        root = Path(raw['report']).parent.parent
        native = json.loads((root / 'native-control.receipt.json').read_bytes())
        assert opening_input_record(raw, native, report)[1] is not None
        assert report['observation_view']['worksheet'] in visible_worksheet_census(root, report)
        accepted.append(row['id'])
        for label, changed in mutations(report):
            for kind, check in [('context', lambda: opening_input_record(raw, native, changed)),
                                ('census', lambda: visible_worksheet_census(root, changed))]:
                try:
                    check()
                except (ValueError, KeyError, TypeError):
                    rejected.append({'case': row['id'], 'check': kind, 'mutation': label})
                else:
                    raise AssertionError('Forged context accepted: ' + label)
    assert len(accepted) == 3 and len(rejected) == 198
    result = {'at': time.time(), 'status': 'three_contexts_accepted_198_forged_context_routes_rejected',
              'accepted': accepted, 'rejected': rejected,
              'bindings': {str(BASE / name): digest(BASE / name) for name in
                           [Path(__file__).name, 'worksheet_view_native_evidence_v2.py',
                            'worksheet_view_package_evidence_v1.py', 'shared_string_native_evidence_v3.py']},
              'scope': 'Context and census controls only. No corpus credit.'}
    with (BASE / 'worksheet-view-context-controls-20261212-1410.json').open('x') as stream:
        json.dump(result, stream, indent=2)
    print('Three actual contexts accepted;198forged context/census routes rejected.')


if __name__ == '__main__':
    main()
