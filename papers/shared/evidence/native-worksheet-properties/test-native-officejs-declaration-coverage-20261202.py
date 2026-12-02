"""Exercise declaration resolution without weakening raw pixel observations."""
import copy
import hashlib
import json
from pathlib import Path

import native_declaration_coverage as coverage
import native_officejs_declaration_properties as properties
import qualify_officejs_declaration_properties as qualifier

BASE = Path(__file__).parent
RECEIPT = Path('G:/deltasieve-work/post-icde2027/native-worksheet-inventory-v74-controls4-20261202/case-998472/receipt.json')
receipt = qualifier.read(RECEIPT)
row = {key: receipt[key] for key in ('corpus', 'name', 'original', 'sheetshrink', 'original_sha256', 'sheetshrink_sha256')}
row['worksheets'] = qualifier.unbound_declarations(row['original'])
record = qualifier.qualify(row, RECEIPT, BASE / 'runtime-native-worksheet-inventory-v74-admission-20261202.json')
report = qualifier.read(record['source_audit'])
negative_checks = 0
for lane in ('O', 'SD'):
    for mutation in ('pid', 'stage', 'complete', 'occupied', 'formatting', 'shape', 'chart', 'visibility', 'missing'):
        changed = copy.deepcopy(report)
        observed = changed['native_worksheet_inventories'][lane]
        sheet = next(item for item in observed['inventory']['items'] if item['name'] == 'Daily Macro')
        if mutation == 'pid': observed['excel_pid'] = -1
        elif mutation == 'stage': observed['stage'] = 'after_save'
        elif mutation == 'complete': observed['inventory']['complete'] = False
        elif mutation == 'occupied': sheet['used_range']['is_null'] = False
        elif mutation == 'formatting': sheet['used_range']['includes_formatting'] = False
        elif mutation == 'shape': sheet['drawing_objects']['shapes'] = 1
        elif mutation == 'chart': sheet['drawing_objects']['charts'] = 1
        elif mutation == 'visibility': sheet['visibility'] = 'Hidden'
        elif mutation == 'missing': del changed['native_worksheet_inventories'][lane]
        try:
            properties.verify_empty_veryhidden_observations(row, changed)
        except ValueError:
            negative_checks += 1
        else:
            raise AssertionError(mutation)

observation = dict(methodology_status='current_native_verified_workflow',
                   candidate_sha256=row['sheetshrink_sha256'], original_sha256=row['original_sha256'],
                   different_regions=3, raw_finding_marker='retain-this-finding')
for method in coverage.DECLARATION_METHODS:
    candidate = copy.deepcopy(row)
    candidate.update(sheetshrink_validation_status='producer_revision_native_done_sheet_declarations_unresolved',
                     evidence_candidates=[copy.deepcopy(observation)])
    proof = dict(record, status=method)
    coverage.attach_declaration_evidence(candidate, proof)
    assert candidate['evidence_candidates'] == [observation]
    assert candidate['sheetshrink_validation_status'] == 'native_current_workflow_completed_with_findings'
    assert not any(coverage.declaration_issue_unresolved(sheet, candidate) for sheet in candidate['worksheets'])
    candidate['native_declaration_evidence']['candidate_sha256'] = 'wrong-input'
    assert all(coverage.declaration_issue_unresolved(sheet, candidate) for sheet in candidate['worksheets'])

candidate = copy.deepcopy(row)
candidate.update(sheetshrink_validation_status='awaiting_evidence_or_native_comparison', evidence_candidates=[])
coverage.attach_declaration_evidence(candidate, record)
assert candidate['sheetshrink_validation_status'] == 'awaiting_evidence_or_native_comparison'
assert candidate['evidence_candidates'] == []
assert negative_checks == 18
proof = dict(status='passed', negative_checks=negative_checks,
             methods_checked=list(coverage.DECLARATION_METHODS),
             findings_preserved=True, missing_comparison_not_promoted=True,
             foreign_candidate_unresolved=True,
             source_hashes={name: qualifier.digest(BASE / name) for name in (
                 'native_officejs_declaration_properties.py', 'qualify_officejs_declaration_properties.py',
                 'native_declaration_coverage.py', Path(__file__).name)},
             scope='Tests plus exact native-control property evidence. No corpus coverage matrix rewritten.')
output = BASE / 'native-officejs-declaration-coverage-checks-20261202.json'
with output.open('x', encoding='utf-8') as stream:
    json.dump(proof, stream, indent=2)
print(json.dumps(proof, indent=2))
