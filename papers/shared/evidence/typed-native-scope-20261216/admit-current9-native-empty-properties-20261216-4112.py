"""Apply the existing paired native empty-property gate to nine exact declarations."""
from collections import Counter
from copy import deepcopy
import gzip
import importlib.util
import json
from pathlib import Path
import time

from producer_revision_evidence import digest

BASE = Path(__file__).parent
ROOT = Path('G:/deltasieve-work/post-icde2027/current9-empty-properties-20261216-4112')
SOURCE = Path('G:/deltasieve-work/post-icde2027/current48-chart-contexts-20261216-4110/hidden-contexts.jsonl.gz')


def load_gate():
    path = BASE / 'audit-hidden-view-scope-20261213-2429.py'
    spec = importlib.util.spec_from_file_location('existing_empty_gate', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert not ROOT.exists()
    assert digest(SOURCE) == '57f010dae4398cbff0c6f55cf6c5d7401f4ddb42c929c18a1c7d65d06dee2911'
    audit_path = BASE / 'normal6-matrix-independent-preservation-20261216-4104.json'
    admission_path = Path('G:/deltasieve-work/post-icde2027/normal6-matrix-admission-20261216-4103/proof.json')
    audit, admission = [json.loads(p.read_bytes()) for p in (audit_path, admission_path)]
    assert audit['admission_sha256'] == digest(admission_path)
    assert digest(admission['entries']) == admission['entries_sha256']
    entries = json.loads(Path(admission['entries']).read_bytes())
    properties = {}
    bindings = {str(p): digest(p) for p in (Path(__file__), SOURCE, audit_path, admission_path, BASE / 'audit-hidden-view-scope-20261213-2429.py')}
    gate = load_gate()
    ROOT.mkdir()
    controls = []
    for entry in entries:
        report_path = Path(entry['report'])
        assert digest(report_path) == entry['report_sha256']
        receipt_path = report_path.parent.parent / 'native-control.receipt.json'
        receipt = json.loads(receipt_path.read_bytes())
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
        bindings[str(report_path)] = digest(report_path)
        bindings[str(receipt_path)] = digest(receipt_path)
        for sheet in entry['normal_scope']['typed_inventory']:
            if sheet['kind'] != 'unresolved':
                continue
            evidence = dict(status='paired_native_empty_veryhidden_officejs_properties_verified',
                            original_sha256=entry['original_sha256'], candidate_sha256=entry['candidate_sha256'],
                            declaration_names=[sheet['name']], source_audit=str(report_path), source_audit_sha256=digest(report_path),
                            receipt=str(receipt_path), receipt_sha256=digest(receipt_path),
                            source_qualification=entry['qualification'], source_qualification_sha256=entry['qualification_sha256'])
            row = dict(original_sha256=entry['original_sha256'], sheetshrink_sha256=entry['candidate_sha256'], native_declaration_evidence=evidence)
            tab = dict(name=sheet['name'], index=sheet['order'] + 1)
            assert gate.verified_properties_declaration(row, tab) is True
            controls.append(dict(id=entry['id'], worksheet=sheet['name'], control='real_paired_empty_property_gate', result='passed'))
            bad = deepcopy(row)
            bad['native_declaration_evidence']['candidate_sha256'] = '0' * 64
            assert gate.verified_properties_declaration(bad, tab) is False
            controls.append(dict(id=entry['id'], worksheet=sheet['name'], control='wrong_source_identity_rejected', result='passed'))
            properties[(entry['original_sha256'], entry['candidate_sha256'], sheet['name'])] = evidence
    assert len(properties) == 9 and len(controls) == 18
    # Mutation controls bind newly hashed report copies: they test actual
    # property checks, rather than merely causing a hash mismatch.
    first = entries[0]
    report = json.loads(Path(first['report']).read_bytes())
    name = next(s['name'] for s in first['normal_scope']['typed_inventory'] if s['kind'] == 'unresolved')
    original_evidence = properties[(first['original_sha256'], first['candidate_sha256'], name)]
    for label, field, value in (
        ('formatted_used_range', 'used_range', {'address': 'A1', 'includes_formatting': True, 'is_null': False}),
        ('drawing_present', 'drawing_objects', {'charts': 1, 'shapes': 0}),
        ('wrong_visibility', 'visibility', 'Hidden'),
    ):
        changed = deepcopy(report)
        item = next(i for i in changed['native_worksheet_inventories']['SD']['inventory']['items'] if i['name'] == name)
        item[field] = value
        path = ROOT / (label + '.json')
        path.write_text(json.dumps(changed), encoding='utf-8')
        evidence = dict(original_evidence, source_audit=str(path), source_audit_sha256=digest(path))
        row = dict(original_sha256=first['original_sha256'], sheetshrink_sha256=first['candidate_sha256'], native_declaration_evidence=evidence)
        tab = dict(name=name, index=item['position'] + 1)
        assert gate.verified_properties_declaration(row, tab) is False
        controls.append(dict(control=label + '_rejected', synthetic=True, result='passed'))
        bindings[str(path)] = digest(path)
    output = ROOT / 'hidden-contexts.jsonl.gz'
    changed = set()
    counts = Counter()
    with gzip.open(SOURCE, 'rt', encoding='utf-8') as incoming, gzip.open(output, 'xt', encoding='utf-8') as outgoing:
        for line in incoming:
            row = json.loads(line)
            key = (row['original_sha256'], row['candidate_sha256'], row['worksheet'])
            if key in properties:
                assert key not in changed
                assert row['kind'] == 'unresolved' and row['stored_visibility'] == 'veryHidden'
                assert row['category'] == 'current_producer_explicit_context_required'
                row['previous_category'] = row['category']
                row['category'] = 'source_bound_existing_native_empty_properties'
                row['native_declaration_evidence'] = properties[key]
                row['coverage_credit'] = True
                row['full_input_sha256_verified_by_context_qualification'] = True
                row['scope'] = 'Current-source paired Office.js very-hidden worksheet properties: null used range including formatting and zero charts/shapes. No paired pixel comparison, general unresolved-tab waiver or researcher review.'
                changed.add(key)
            counts[row['category']] += 1
            outgoing.write(json.dumps(row, separators=(',', ':')) + '\n')
    assert len(changed) == 9 and sum(counts.values()) == 9788
    proof = dict(at=time.time(), status='current9_native_empty_properties_pending_preservation', source=str(SOURCE), source_sha256=digest(SOURCE), output=str(output), output_sha256=digest(output),
                 changed_contexts=9, controls=controls, categories=dict(counts), bindings=bindings, scope='Existing deterministic property gate, no new native run, no image equality or researcher review inferred. Raw unresolved declarations were independently source-qualified by typed v2.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print('Nine current declarations satisfy the existing paired empty-property gate;21 controls passed.')


if __name__ == '__main__':
    main()
