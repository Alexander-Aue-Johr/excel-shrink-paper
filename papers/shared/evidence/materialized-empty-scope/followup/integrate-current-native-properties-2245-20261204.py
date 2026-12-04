"""Merge closed native successes and existing declaration properties without erasing history."""
import collections
import copy
import gzip
import importlib.util
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
from producer_revision_evidence import digest, record_digest
from native_direct_declaration_coverage import attach_declaration_evidence, declaration_pair_matches
from qualify_officejs_declaration_properties import qualify

BASE = Path(__file__).parent
SOURCE = BASE / 'coverage-matrix-border-padding-1919-20261204-r8.jsonl.gz'
OUTPUT = BASE / 'coverage-matrix-border-padding-1919-20261204-r9.jsonl.gz'
LEDGER = BASE / 'qualified-current-declaration-properties-2245-20261204.jsonl.gz'
PROOF = BASE / 'current-native-property-integration-2245-20261204.json'


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        yield from map(json.loads, stream)


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, BASE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def payloads(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        import hashlib
        return {name:hashlib.sha256(archive.read(name)).hexdigest() for name in names}


def bind_property_record(row, record, certificates, bridge):
    record = copy.deepcopy(record)
    record['effective_candidate_sha256'] = row['sheetshrink_sha256']
    for role in ('original','sheetshrink'):
        assert digest(Path(row[role])) == row[role+'_sha256']
    negative_count = 0
    if record['candidate_sha256'] != row['sheetshrink_sha256']:
        key = row['corpus'],row['name'],record['candidate_sha256'],record['source_audit_sha256']
        matches = [item for item in certificates[key]
                   if item['lineage'] == row['producer_revision_lineage']
                   and item['base_record']['receipt_sha256'] == record['receipt_sha256']]
        assert len(matches) == 1, key
        certificate = matches[0]
        receipt = json.loads(Path(record['receipt']).read_bytes())
        _, observed = bridge.observed_input_paths(receipt)
        assert digest(observed) == record['candidate_sha256']
        left, right = payloads(observed), payloads(Path(row['sheetshrink']))
        assert left == right
        lineage = row['producer_revision_lineage']
        record['producer_payload_identity_bridge'] = dict(
            status='observed_declaration_candidate_and_current_payloads_identical',version=2,
            observed_candidate_sha256=record['candidate_sha256'],current_candidate_sha256=row['sheetshrink_sha256'],
            closed_audit_record_sha256=lineage['audit_record_sha256'],closed_audit_binding=lineage['closed_audit'],
            source_native_payload_certificate_sha256=record_digest(certificate),
            direct_observed_payload_bridge=certificate['direct_observed_payload_bridge'],
            fresh_payload_map_sha256=record_digest(left),new_native_execution_performed=False)
        for field in ('observed_candidate_sha256','current_candidate_sha256','prior_revision_candidate_sha256',
                      'closed_audit_record_sha256','receipt_sha256','original_sha256'):
            bad = copy.deepcopy(record)
            bad['producer_payload_identity_bridge']['direct_observed_payload_bridge'][field] = '0'*64
            assert not declaration_pair_matches(row,bad), field
            negative_count += 1
    assert declaration_pair_matches(row,record)
    for field in ('original_sha256','candidate_sha256','effective_candidate_sha256'):
        bad = copy.deepcopy(record)
        bad[field] = '0'*64
        assert not declaration_pair_matches(row,bad), field
        negative_count += 1
    return record, negative_count


def audit_preservation(before, after):
    if not isinstance(before.get('worksheets'), list):
        # Preserve missing inventories as missing; never coerce them into an
        # empty worksheet list or infer validation for the affected input.
        assert after == before, 'Row without worksheet inventory must remain unchanged'
        return
    allowed = {'sheetshrink_validation_status','native_comparison_result','native_declaration_evidence',
               'worksheets','evidence_candidates','capture_extent_revalidation','capture_extent_review_required'}
    for key,value in before.items():
        if key not in allowed:
            assert after[key] == value, key
    assert not (set(after)-set(before)-allowed)
    prior = before.get('evidence_candidates',[])
    assert after.get('evidence_candidates',[])[:len(prior)] == prior
    assert len(before['worksheets']) == len(after['worksheets'])
    sheet_allowed = {'validation_status','pixel_comparisons_recorded','capture_extent_review_required',
                     'declaration_issue_resolution','declaration_evidence_source_sha256'}
    for a,b in zip(before['worksheets'],after['worksheets']):
        assert a['name'] == b['name']
        for key,value in a.items():
            if key not in sheet_allowed:
                assert b[key] == value, (a['name'],key)
        assert not (set(b)-set(a)-sheet_allowed)


def main():
    assert not any(path.exists() for path in (OUTPUT,LEDGER,PROOF,OUTPUT.with_name(OUTPUT.name+'.partial-2245')))
    builder = load('builder','build-producer-revision-coverage-identity-v2-2127-20261204.py')
    bridge = load('bridge','verify-native-producer-payload-bridge-v3-1029-20261203.py')
    property_proof_path = BASE/'remaining-native-declaration-qualification-2235-20261204.json'
    property_proof = json.loads(property_proof_path.read_bytes())
    assert digest(SOURCE) == property_proof['source_matrix_sha256']
    assert digest(BASE/'qualify_officejs_declaration_properties.py') == property_proof['qualifier_sha256']
    assert digest(BASE/'native_officejs_declaration_properties.py') == property_proof['property_rule_sha256']
    controls_path = BASE/'native-declaration-property-controls-2241-20261204.json'
    controls = json.loads(controls_path.read_bytes())
    assert controls['helper_sha256'] == property_proof['property_rule_sha256']
    assert len(controls['controls']) == 21 and all(item['rejected'] for item in controls['controls'])
    property_ledger = BASE/'qualified-remaining-native-declarations-2235-20261204.jsonl.gz'
    assert digest(property_ledger) == property_proof['ledger_sha256']
    properties = {(item['record']['corpus'],item['record']['name']):item for item in rows(property_ledger)}
    assert len(properties) == 123
    for path,identity in property_proof['runtime_admissions'].items():
        assert digest(Path(path)) == identity
    native_path = BASE/'qualified-current-runtime108-snapshot-2242-20261204.jsonl.gz'
    native_summary_path = native_path.with_name(native_path.name.removesuffix('.jsonl.gz')+'-summary.json')
    native_summary = json.loads(native_summary_path.read_bytes())
    assert digest(native_path) == native_summary['output_sha256']
    native = collections.defaultdict(list)
    identity_records = []
    for record in rows(native_path):
        if record['rebuilt_comparison_present']:
            native[(record['corpus'],record['name'])].append(record)
        else:
            identity_records.append(record)
    current_admission = BASE/'runtime-column-v108-admission-2105-20261204.json'
    admission = json.loads(current_admission.read_bytes())
    assert digest(Path(admission['qualification_proof'])) == admission['qualification_proof_sha256']
    state_path = BASE/'qualified-recovered-border-padding-payload-reuse-2173-20261204-state.json'
    assert digest(state_path) == 'a14c7beae92e37e6c9e916d477630ccf7f72358cb56fd6ea34e79b7be152a272'
    state = json.loads(state_path.read_bytes())
    certificate_path = Path(state['output'])
    assert state['status'] == 'closed' and digest(certificate_path) == state['output_sha256']
    certificates = collections.defaultdict(list)
    for certificate in rows(certificate_path):
        base = certificate['base_record']
        certificates[(certificate['corpus'],certificate['name'],base['candidate_sha256'],base['report_sha256'])].append(certificate)
    changed = []
    scopes = []
    rejected = []
    count = collections.Counter()
    negative_count = 0
    new_observations = 0
    old_resolved = 0
    examined = 0
    with gzip.open(OUTPUT.with_name(OUTPUT.name+'.partial-2245'),'xt',encoding='utf-8') as stream:
        for row in rows(SOURCE):
            examined += 1
            before = copy.deepcopy(row)
            key = row['corpus'],row['name']
            previous = row.get('evidence_candidates',[])
            observed_keys = {(item.get('original_sha256'),item.get('candidate_sha256'),item.get('report_sha256')) for item in previous}
            additions = []
            for record in native.get(key,[]):
                assert (record['original_sha256'],record['candidate_sha256']) == (row['original_sha256'],row['sheetshrink_sha256'])
                identity = record['original_sha256'],record['candidate_sha256'],record['report_sha256']
                if identity not in observed_keys:
                    additions.append(builder.observation_item(record,'current_native_verified_workflow'))
                    observed_keys.add(identity)
            if additions:
                current = [item for item in previous if item.get('methodology_status') in ('current_native_verified_workflow','native_reused_via_identical_zip_payloads')]
                merged = builder.merge_current_observations(current,additions,row)
                assert all(item in merged for item in current)
                builder.attach_observations(row,merged,reused=not any(item['methodology_status']=='current_native_verified_workflow' for item in merged))
                row['evidence_candidates'] = previous + additions
                new_observations += len(additions)
            property_record = None
            if key in properties:
                item = properties[key]
                record = item['record']
                receipt_path = Path(record['receipt'])
                assert digest(receipt_path) == record['receipt_sha256']
                receipt = json.loads(receipt_path.read_bytes())
                original,candidate = bridge.observed_input_paths(receipt)
                observed_row = dict(row,original=str(original),sheetshrink=str(candidate),sheetshrink_sha256=record['candidate_sha256'])
                fresh = qualify(observed_row,receipt_path,Path(item['admission']))
                assert fresh == record
                property_record = record
            elif not row.get('native_declaration_evidence') and any(sheet.get('issue') for sheet in row.get('worksheets',[])):
                for record in reversed(native.get(key,[])):
                    try:
                        property_record = qualify(row,Path(record['receipt']),current_admission)
                    except (ValueError,KeyError,FileNotFoundError,ET.ParseError,zipfile.BadZipFile) as failure:
                        rejected.append(dict(corpus=row['corpus'],name=row['name'],receipt=record['receipt'],reason=repr(failure)))
                    else:
                        break
            if property_record:
                bound,negatives = bind_property_record(row,property_record,certificates,bridge)
                attach_declaration_evidence(row,bound)
                scopes.append(bound)
                negative_count += negatives
            audit_preservation(before,row)
            if row != before:
                changed.append(dict(corpus=row['corpus'],name=row['name'],before=before['sheetshrink_validation_status'],after=row['sheetshrink_validation_status'],added_observations=len(additions),declaration_scope_attached=bool(property_record)))
            if before['sheetshrink_validation_status']=='producer_revision_native_done_sheet_declarations_unresolved' and row['sheetshrink_validation_status']!=before['sheetshrink_validation_status']:
                old_resolved += 1
            count[row['sheetshrink_validation_status']] += 1
            stream.write(json.dumps(row,ensure_ascii=False)+'\n')
    assert examined == 40600
    OUTPUT.with_name(OUTPUT.name+'.partial-2245').replace(OUTPUT)
    with gzip.open(LEDGER,'xt',encoding='utf-8') as stream:
        for record in scopes:
            stream.write(json.dumps(record)+'\n')
    proof = dict(status='closed_native_observations_and_property_scopes_integrated_history_preserved',
                 source_sha256=digest(SOURCE),output=str(OUTPUT),output_sha256=digest(OUTPUT),rows=examined,
                 changed=changed,counts=dict(count),newly_attached_native_observations=new_observations,
                 declaration_scopes=len(scopes),previous_declaration_workbooks_resolved=old_resolved,
                 property_rejections=rejected,qualified_declaration_ledger_sha256=digest(LEDGER),
                 native_snapshot_sha256=digest(native_path),native_snapshot_summary_sha256=digest(native_summary_path),
                 existing_property_qualification_sha256=digest(property_proof_path),property_controls_sha256=digest(controls_path),
                 native_identity_records_deferred_to_identity_adapter=len(identity_records),
                 identity_record_receipts=[dict(receipt=r['receipt'],receipt_sha256=r['receipt_sha256']) for r in identity_records],
                 negative_input_binding_controls=negative_count,new_native_executions_performed_by_reconciliation=0,
                 researcher_reviewed=False,
                 scope='Newly attached observations are actual closed producer1919 native runs from the frozen queue snapshot, not executions created by reconciliation. Identity-only controls stay separate. Original observations, findings, failed histories and input identities are preserved. Diagnostic-labeled old receipt remains refused; its ordinary Enron repeat has independent source evidence. No completed corpus, stability window or human review claim.')
    with PROOF.open('x',encoding='utf-8') as stream:
        json.dump(proof,stream,indent=2)
    print(json.dumps({key:value for key,value in proof.items() if key not in ('changed','identity_record_receipts','property_rejections')}))


if __name__ == '__main__':
    main()
